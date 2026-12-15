"""Export and check the browser's quantized E5 artifacts on CPU."""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
from pathlib import Path
from shutil import copy2, copytree
from tempfile import TemporaryDirectory

import numpy as np

from mapa_errores.text import format_passage, format_query

DIM = 384
MODEL_FILE = Path("onnx/model_quantized.onnx")
FP32_MODEL_FILE = Path("onnx/model.onnx")
BATCH_SIZE = 16
PARITY_QUERIES = 20
PARITY_MIN_MATCHES = 18
FIXTURE_BANK = Path(__file__).resolve().parents[3] / "contracts" / "fixtures" / "bank.json"


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def json_bytes(value: dict) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


@contextmanager
def compatible_checkpoint(model_id: str) -> Iterator[str]:
    """Load the 6.x sentence normalizer with the 5.x ONNX export dependencies."""
    source = Path(model_id)
    modules_path = source / "modules.json"
    modules = read_json(modules_path) if modules_path.is_file() else []
    normalizers = [
        module for module in modules if module["type"] == "sentence_transformers.base.modules.normalize.Normalize"
    ]
    if not normalizers:
        yield model_id
        return

    for module in normalizers:
        config_path = source / module["path"] / "config.json"
        config = read_json(config_path) if config_path.is_file() else {}
        if (
            config.get("module_input_name", "sentence_embedding") != "sentence_embedding"
            or config.get("module_output_name") not in (None, "sentence_embedding")
        ):
            raise ValueError("The export environment supports only normalization of sentence embeddings")
        module["type"] = "sentence_transformers.sentence_transformer.modules.normalize.Normalize"

    with TemporaryDirectory(prefix="p5-checkpoint-") as temporary:
        copy = Path(temporary) / "model"
        copytree(source, copy)
        (copy / "modules.json").write_text(json.dumps(modules, indent=2), encoding="utf-8")
        yield str(copy)


def map_catalog(source: dict) -> dict:
    fields = ("id", "name", "description", "topic", "activity")
    if source["version"] != 1:
        raise ValueError("Expected a version 1 catalogue")
    items = [{field: item[field] for field in fields} for item in source["items"]]
    if not items or len({item["id"] for item in items}) != len(items):
        raise ValueError("Catalogue must have at least one item and unique error IDs")
    return {"version": 1, "language": source["language"], "items": items}


def normalize_rows(vectors: np.ndarray) -> np.ndarray:
    vectors = np.asarray(vectors, dtype=np.float32)
    if vectors.ndim != 2 or vectors.shape[1] != DIM:
        raise ValueError(f"Expected a matrix of {DIM}-dimensional embeddings")
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    if not np.all(np.isfinite(norms) & (norms > 0)):
        raise ValueError("Embedding rows must have finite, positive norms")
    return vectors / norms


def catalog_f32(vectors: np.ndarray) -> bytes:
    return normalize_rows(vectors).astype("<f4", copy=False).tobytes(order="C")


def make_manifest(model_id: str, variant: str, threshold: float, catalog: bytes, count: int) -> dict:
    if not -1 <= threshold <= 1:
        raise ValueError("Threshold must be a cosine score between -1 and 1")
    return {
        "model_id": model_id,
        "variant": variant,
        "dim": DIM,
        "n_catalog": count,
        "catalog_sha256": sha256(catalog).hexdigest(),
        "threshold": threshold,
        "metrics": {},
        "created": date.today().isoformat(),
    }


def _top_indices(scores: np.ndarray, k: int) -> np.ndarray:
    return np.argsort(-scores, axis=-1, kind="stable")[..., :k]


def model_tags(ids: list[str], scores: np.ndarray, threshold: float = -1.0) -> list[dict]:
    # Below the abstention threshold the model has no usable hypothesis, so the option stays untagged.
    return [
        {"error": ids[position], "score": float(np.clip(scores[position], -1, 1)), "source": "model"}
        for position in _top_indices(scores, 3)
        if scores[position] >= threshold
    ]


def gold_tags(
    labels: list[dict], distractors: set[tuple[str, str]], catalog_ids: set[str]
) -> dict[tuple[str, str], list[dict]]:
    tags = {key: [] for key in distractors}
    seen = set()
    for row in labels:
        key = (row["question_id"], row["option"])
        if key not in tags or key in seen:
            raise ValueError("Labels must refer to unique bank distractors")
        seen.add(key)
        errors = [row["error"], row.get("second_error")]
        for error in dict.fromkeys(errors):
            if not error or error in {"ambiguo", "fuera del catálogo", "fuera_del_catalogo"}:
                continue
            if error not in catalog_ids:
                raise ValueError("Label refers to an unknown catalogue error")
            tags[key].append({"error": error, "score": 1.0, "source": "gold"})
    return tags


def distractor_queries(bank: dict):
    for question in bank["questions"]:
        options = question["options"]
        correct = options[question["answer"]]
        for letter in "ABCD":
            if letter != question["answer"]:
                yield (question["id"], letter), format_query(question["stem"], correct, options[letter])


def catalogue_texts(catalog: dict) -> list[str]:
    return [format_passage(item["name"]) for item in catalog["items"]]


def quantize_token_embeddings(source: Path, destination: Path) -> None:
    from onnx import TensorProto, helper, load, numpy_helper, save

    model = load(source)
    graph = model.graph
    table_index, table = next(
        (index, tensor) for index, tensor in enumerate(graph.initializer)
        if tensor.name.endswith(".word_embeddings.weight")
    )
    gather_index, gather = next(
        (index, node) for index, node in enumerate(graph.node)
        if node.op_type == "Gather" and node.input[0] == table.name
    )
    values = numpy_helper.to_array(table)
    weights = np.empty(values.shape, dtype=np.int8)
    scales = np.empty((len(values), 1), dtype=np.float32)
    for start in range(0, len(values), 4096):
        block = values[start:start + 4096]
        scale = np.maximum(np.max(np.abs(block), axis=1, keepdims=True) / 127, np.finfo(np.float32).tiny)
        scales[start:start + len(block)] = scale
        weights[start:start + len(block)] = np.rint(block / scale).astype(np.int8)

    name, ids, output = table.name, gather.input[1], gather.output[0]
    del graph.initializer[table_index]
    graph.initializer.extend([
        numpy_helper.from_array(weights, name + "_int8"),
        numpy_helper.from_array(scales, name + "_scales"),
    ])
    del graph.node[gather_index]
    # Dequantize only the rows requested by the input tokens.
    nodes = [
        helper.make_node("Gather", [name + "_int8", ids], [output + "_int8"]),
        helper.make_node("Cast", [output + "_int8"], [output + "_fp32"], to=TensorProto.FLOAT),
        helper.make_node("Gather", [name + "_scales", ids], [output + "_scale"]),
        helper.make_node("Mul", [output + "_fp32", output + "_scale"], [output]),
    ]
    for index, node in enumerate(nodes, gather_index):
        graph.node.insert(index, node)
    destination.parent.mkdir(parents=True, exist_ok=True)
    save(model, destination)


def export_model(model_id: str, directory: Path, *, include_fp32: bool = False) -> None:
    from sentence_transformers import SentenceTransformer

    with compatible_checkpoint(model_id) as checkpoint:
        model = SentenceTransformer(
            checkpoint, device="cpu", backend="onnx",
            model_kwargs={"export": True, "provider": "CPUExecutionProvider"},
        )
        encoder = model[0].auto_model
        quantize_token_embeddings(encoder.path, directory / MODEL_FILE)
        if include_fp32:
            # The E5-small export stores its tensors inside the ONNX graph.
            copy2(encoder.path, directory / FP32_MODEL_FILE)
        encoder.config.save_pretrained(directory)
        tokenizer = model.tokenizer
        tokenizer.model_max_length = model.max_seq_length
        tokenizer.save_pretrained(directory)
    for path in (MODEL_FILE, Path("config.json"), Path("tokenizer.json"), Path("tokenizer_config.json")):
        if not (directory / path).is_file():
            raise ValueError(f"Export did not produce {path.as_posix()}")


class QuantizedEncoder:
    def __init__(self, model_directory: Path, *, graph: Path | None = None, threads: int | None = None):
        from onnxruntime import InferenceSession, SessionOptions
        from transformers import AutoTokenizer

        self.tokenizer = AutoTokenizer.from_pretrained(model_directory, local_files_only=True)
        options = None
        if threads is not None:
            options = SessionOptions()
            options.intra_op_num_threads = threads
            options.inter_op_num_threads = 1
        self.session = InferenceSession(
            str(graph or model_directory / MODEL_FILE), sess_options=options, providers=["CPUExecutionProvider"],
        )
        self.input_names = [item.name for item in self.session.get_inputs()]

    def encode(self, texts: list[str]) -> np.ndarray:
        rows = []
        for start in range(0, len(texts), BATCH_SIZE):
            tokens = self.tokenizer(
                texts[start:start + BATCH_SIZE], padding=True, truncation=True, return_tensors="np",
                return_token_type_ids="token_type_ids" in self.input_names,
            )
            inputs = {name: tokens[name] for name in self.input_names}
            hidden, = self.session.run(["last_hidden_state"], inputs)
            mask = tokens["attention_mask"][..., None].astype(np.float32)
            rows.append((hidden * mask).sum(axis=1) / mask.sum(axis=1))
        return normalize_rows(np.concatenate(rows))


def export_artifacts(
    model_id: str, catalogue_path: Path, bank_path: Path, labels_path: Path | None,
    variant: str, threshold: float, out: Path, *, include_fp32: bool = False,
) -> None:
    catalog = map_catalog(read_json(catalogue_path))
    raw_catalog = json_bytes(catalog)
    ids = [item["id"] for item in catalog["items"]]
    manifest = make_manifest(model_id, variant, threshold, raw_catalog, len(ids))
    bank = read_json(bank_path)
    queries = dict(distractor_queries(bank))
    if labels_path is not None:
        labels = read_json(labels_path)
        tags = gold_tags(labels if isinstance(labels, list) else labels["labels"], set(queries), set(ids))

    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="p5-", dir=out.parent) as temporary:
        staging = Path(temporary)
        export_model(model_id, staging / "model", include_fp32=include_fp32)
        encoder = QuantizedEncoder(staging / "model")
        raw_vectors = catalog_f32(encoder.encode(catalogue_texts(catalog)))
        if labels_path is None:
            vectors = np.frombuffer(raw_vectors, dtype="<f4").reshape(len(ids), DIM)
            scores = encoder.encode(list(queries.values())) @ vectors.T
            tags = {key: model_tags(ids, row, threshold) for key, row in zip(queries, scores, strict=True)}
        del encoder

        for question in bank["questions"]:
            question["tags"] = {
                letter: tags[question["id"], letter] for letter in "ABCD" if letter != question["answer"]
            }
        (staging / "catalog.json").write_bytes(raw_catalog)
        (staging / "catalog.f32").write_bytes(raw_vectors)
        (staging / "bank.json").write_bytes(json_bytes(bank))
        (staging / "manifest.json").write_bytes(json_bytes(manifest))
        for path in sorted(staging.rglob("*"), key=lambda path: path.name == "manifest.json"):
            if path.is_file():
                destination = out / path.relative_to(staging)
                destination.parent.mkdir(parents=True, exist_ok=True)
                path.replace(destination)


@dataclass(frozen=True)
class Parity:
    total: int
    same_top_five: int
    same_order: int
    same_top_one: int


def ranking_parity(reference: np.ndarray, candidate: np.ndarray) -> Parity:
    if reference.ndim != 2 or reference.shape != candidate.shape or not reference.shape[1]:
        raise ValueError("Rankings must have the same nonempty top-k layout")
    return Parity(
        total=len(reference),
        same_top_five=int(np.all(np.sort(reference, axis=1) == np.sort(candidate, axis=1), axis=1).sum()),
        same_order=int(np.all(reference == candidate, axis=1).sum()),
        same_top_one=int((reference[:, 0] == candidate[:, 0]).sum()),
    )


def parity_queries(bank_path: Path | None) -> list[str]:
    bank = read_json(bank_path or FIXTURE_BANK)
    queries = [text for _, text in distractor_queries(bank)]
    if bank_path is None:
        for question in bank["questions"]:
            wrong = next(letter for letter in "ABCD" if letter != question["answer"])
            options = question["options"]
            queries.append(format_query(question["stem"], options[wrong], options[question["answer"]]))
    if len(queries) < PARITY_QUERIES:
        raise ValueError(f"Parity requires at least {PARITY_QUERIES} distractor queries")
    return queries[:PARITY_QUERIES]


def check_parity(model_id: str, artifacts: Path, bank_path: Path | None) -> Parity:
    from sentence_transformers import SentenceTransformer

    catalog = read_json(artifacts / "catalog.json")
    passages = catalogue_texts(catalog)
    if len(passages) < 5:
        raise ValueError("Parity requires at least five catalogue items")
    queries = parity_queries(bank_path)
    with compatible_checkpoint(model_id) as checkpoint:
        pytorch = SentenceTransformer(checkpoint, device="cpu")
        pt = pytorch.encode(
            passages + queries, batch_size=BATCH_SIZE, normalize_embeddings=True, show_progress_bar=False,
        )
        del pytorch
    pt_top = _top_indices(pt[len(passages):] @ pt[:len(passages)].T, 5)

    encoder = QuantizedEncoder(artifacts / "model")
    onnx_catalog = np.fromfile(artifacts / "catalog.f32", dtype="<f4").reshape(len(passages), DIM)
    onnx_top = _top_indices(encoder.encode(queries) @ onnx_catalog.T, 5)
    return ranking_parity(pt_top, onnx_top)
