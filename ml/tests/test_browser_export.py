import hashlib
import json
import struct
import sys
from pathlib import Path

import numpy as np
import pytest

# An explicit test path can make pytest use ml/pyproject.toml from ml/export/.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mapa_errores.browser_export import (
    catalog_f32,
    check_parity,
    compatible_checkpoint,
    export_artifacts,
    gold_tags,
    json_bytes,
    make_manifest,
    map_catalog,
    model_tags,
    quantize_token_embeddings,
)

FIXTURES = Path(__file__).resolve().parents[2] / "contracts" / "fixtures"


def test_checkpoint_compatibility_preserves_the_trained_files(tmp_path):
    original = tmp_path / "checkpoint"
    normalize = original / "2_Normalize"
    normalize.mkdir(parents=True)
    new_type = "sentence_transformers.base.modules.normalize.Normalize"
    modules = [{"type": new_type, "path": "2_Normalize"}]
    (original / "modules.json").write_text(json.dumps(modules), encoding="utf-8")
    (normalize / "config.json").write_text(
        '{"module_input_name":"sentence_embedding","module_output_name":"sentence_embedding"}',
        encoding="utf-8",
    )
    (original / "model.safetensors").write_bytes(b"test weights")

    with compatible_checkpoint(str(original)) as model_id:
        copy = Path(model_id)
        updated = json.loads((copy / "modules.json").read_text(encoding="utf-8"))
        assert updated == [{
            "type": "sentence_transformers.sentence_transformer.modules.normalize.Normalize",
            "path": "2_Normalize",
        }]
        assert (copy / "model.safetensors").read_bytes() == b"test weights"

    assert json.loads((original / "modules.json").read_text(encoding="utf-8")) == modules
    assert not copy.exists()


def test_catalog_f32_is_row_major_little_endian_and_normalized():
    vectors = np.zeros((2, 384))
    vectors[0, :2] = [3, 4]
    vectors[1, -1] = -10
    raw = catalog_f32(vectors)
    assert raw == struct.pack("<768f", 0.6, 0.8, *([0] * 765), -1)


def test_manifest_hashes_exact_utf8_catalog_bytes():
    raw = json_bytes({"items": [{"name": "Fracción"}]})
    assert raw.endswith(b"\n")
    assert b"\r" not in raw
    assert "Fracción".encode() in raw
    manifest = make_manifest("example/e5", "eedi", 0.8, raw, 1)
    assert manifest["catalog_sha256"] == hashlib.sha256(raw).hexdigest()
    assert (manifest["n_catalog"], manifest["dim"], manifest["metrics"]) == (1, 384, {})


def test_catalogue_draft_mapping_keeps_order_and_drops_editorial_fields():
    draft = {
        "version": 1,
        "language": "es",
        "notes": "draft",
        "items": [
            {"id": "E002", "name": "Potencia", "description": "", "topic": "álgebra",
             "activity": "", "status": "draft"},
            {"id": "E001", "name": "Razón", "description": "Descripción",
             "topic": "proporciones", "activity": "Práctica"},
        ],
    }
    assert map_catalog(draft) == {
        "version": 1,
        "language": "es",
        "items": [
            {"id": "E002", "name": "Potencia", "description": "", "topic": "álgebra", "activity": ""},
            draft["items"][1],
        ],
    }


def test_model_tags_are_sorted_stable_bounded_and_limited_to_three():
    assert model_tags(["E001", "E002", "E003", "E004"], np.array([-0.2, 0.7, 1.001, 0.7])) == [
        {"error": "E003", "score": 1.0, "source": "model"},
        {"error": "E002", "score": 0.7, "source": "model"},
        {"error": "E004", "score": 0.7, "source": "model"},
    ]



def test_model_tags_drop_scores_below_the_threshold():
    assert model_tags(["E001", "E002", "E003"], np.array([0.29, 0.5, 0.31]), threshold=0.32) == [
        {"error": "E002", "score": 0.5, "source": "model"},
    ]
    assert model_tags(["E001"], np.array([0.1]), threshold=0.32) == []

def test_gold_tags_keep_primary_and_secondary_and_allow_abstention():
    tags = gold_tags(
        [
            {"question_id": "Q1", "option": "A", "error": "E002", "second_error": "E001"},
            {"question_id": "Q1", "option": "C", "error": "ambiguo"},
        ],
        {("Q1", "A"), ("Q1", "C"), ("Q1", "D")},
        {"E001", "E002"},
    )
    assert tags == {
        ("Q1", "A"): [
            {"error": "E002", "score": 1.0, "source": "gold"},
            {"error": "E001", "score": 1.0, "source": "gold"},
        ],
        ("Q1", "C"): [],
        ("Q1", "D"): [],
    }


def test_quantized_token_table_preserves_lookup(tmp_path):
    onnx = pytest.importorskip("onnx")
    from onnx import TensorProto, helper, numpy_helper
    from onnx.reference import ReferenceEvaluator

    weights = np.array([[0, 0], [-2, 1], [4, -1]], dtype=np.float32)
    table = numpy_helper.from_array(weights, "encoder.word_embeddings.weight")
    ids = helper.make_tensor_value_info("ids", TensorProto.INT64, [3])
    output = helper.make_tensor_value_info("embedding", TensorProto.FLOAT, [3, 2])
    gather = helper.make_node("Gather", [table.name, ids.name], [output.name])
    graph = helper.make_graph([gather], "token_lookup", [ids], [output], [table])
    source, destination = tmp_path / "model.onnx", tmp_path / "quantized.onnx"
    onnx.save(helper.make_model(graph), source)

    quantize_token_embeddings(source, destination)

    model = onnx.load(destination)
    onnx.checker.check_model(model)
    assert [item.data_type for item in model.graph.initializer] == [TensorProto.INT8, TensorProto.FLOAT]
    embeddings, = ReferenceEvaluator(model).run(None, {"ids": np.array([2, 0, 1], dtype=np.int64)})
    np.testing.assert_allclose(embeddings, [[4, -1], [0, 0], [-2, 1]], atol=0.02, rtol=0)


@pytest.mark.slow
def test_quantized_export_matches_pytorch_top_five(tmp_path):
    pytest.importorskip("onnx")
    pytest.importorskip("onnxruntime")
    model = "intfloat/multilingual-e5-small"
    export_artifacts(
        model, FIXTURES / "catalog.json", FIXTURES / "bank.json", None, "libre", 0.8, tmp_path
    )
    result = check_parity(model, tmp_path, None)
    assert result.total == 20
    assert result.same_top_five >= 18, result
