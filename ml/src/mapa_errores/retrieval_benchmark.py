"""CPU latency, process peak memory and ranking parity for local retrieval backends."""

import hashlib
import platform
import sys
from collections.abc import Callable, Iterable
from dataclasses import asdict
from importlib.metadata import version
from itertools import combinations
from pathlib import Path
from time import perf_counter_ns

import numpy as np

from mapa_errores.browser_export import (
    BATCH_SIZE,
    DIM,
    MODEL_FILE,
    QuantizedEncoder,
    _top_indices,
    catalogue_texts,
    compatible_checkpoint,
    ranking_parity,
    read_json,
)


def peak_resident_bytes() -> int:
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                *[(name, ctypes.c_size_t) for name in (
                    "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage",
                    "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage",
                )],
            ]

        current_process = ctypes.windll.kernel32.GetCurrentProcess
        current_process.restype = wintypes.HANDLE
        get_memory = ctypes.windll.psapi.GetProcessMemoryInfo
        get_memory.argtypes = (wintypes.HANDLE, ctypes.POINTER(ProcessMemoryCounters), wintypes.DWORD)
        get_memory.restype = wintypes.BOOL
        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        if not get_memory(current_process(), ctypes.byref(counters), counters.cb):
            raise ctypes.WinError()
        return counters.PeakWorkingSetSize

    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024


def stored_catalogue(artifacts: Path, count: int) -> np.ndarray:
    manifest = read_json(artifacts / "manifest.json")
    raw = (artifacts / "catalog.json").read_bytes()
    if (manifest["dim"], manifest["n_catalog"]) != (DIM, count):
        raise ValueError("Manifest dimensions do not match the catalogue")
    if hashlib.sha256(raw).hexdigest() != manifest["catalog_sha256"]:
        raise ValueError("The catalogue has changed since the manifest was generated")
    rows = np.fromfile(artifacts / "catalog.f32", dtype="<f4")
    if rows.size != count * DIM:
        raise ValueError("The catalogue vectors have the wrong shape")
    vectors = rows.reshape(count, DIM)
    if not np.allclose(np.linalg.norm(vectors, axis=1), 1.0, rtol=0, atol=1e-4):
        raise ValueError("The catalogue vectors must have finite unit norms")
    return vectors


def timed_rankings(
    encode: Callable[[list[str]], np.ndarray], queries: list[str],
    vectors: np.ndarray, repeats: int,
) -> tuple[dict, np.ndarray]:
    def run(query):
        start = perf_counter_ns()
        scores = np.clip((encode([query]) @ vectors.T)[0], -1, 1)
        ranking = _top_indices(scores, len(scores))
        elapsed_ms = (perf_counter_ns() - start) / 1_000_000
        return scores, ranking, elapsed_ms

    _, _, first = run(queries[0])
    samples = []
    rows = []
    for repetition in range(repeats):
        for query in queries:
            scores, _, elapsed_ms = run(query)
            if repetition == 0:
                rows.append(scores)
            samples.append(elapsed_ms)
    matrix = np.stack(rows)
    if not np.isfinite(matrix).all():
        raise ValueError("The backend returned a nonfinite similarity score")
    return {
        "first_query_ms": first,
        "warm_query_ms_p50": float(np.percentile(samples, 50)),
        "warm_query_ms_p95": float(np.percentile(samples, 95)),
        "warm_query_samples": len(samples),
    }, matrix


def benchmark_backend(
    backend: str, artifacts: Path, queries: list[str], repeats: int, threads: int,
    pytorch_checkpoint: Path | None, fp32_graph: Path | None,
) -> tuple[dict, np.ndarray]:
    catalog = read_json(artifacts / "catalog.json")
    passages = catalogue_texts(catalog)
    start = perf_counter_ns()
    if backend == "pytorch_fp32":
        import torch
        from sentence_transformers import SentenceTransformer

        torch.set_num_threads(threads)
        torch.set_num_interop_threads(1)
        with compatible_checkpoint(str(pytorch_checkpoint)) as checkpoint:
            model = SentenceTransformer(checkpoint, device="cpu", local_files_only=True).float()

        def encode(values):
            return model.encode(values, batch_size=BATCH_SIZE, normalize_embeddings=True, show_progress_bar=False)

        vectors = encode(passages)
        weights = list(pytorch_checkpoint.rglob("model*.safetensors"))
        if not weights:
            weights = list(pytorch_checkpoint.rglob("pytorch_model*.bin"))
        runtime = {"torch": version("torch"), "sentence-transformers": version("sentence-transformers")}
    else:
        graph = fp32_graph if backend == "onnx_fp32" else artifacts / "model" / MODEL_FILE
        with graph.open("rb") as weight_file:
            if weight_file.read(42).startswith(b"version https://git-lfs.github.com/spec/v1"):
                raise ValueError("The ONNX file is a Git LFS pointer. Fetch the committed LFS object first.")
        weights = [graph]
        encoder = QuantizedEncoder(artifacts / "model", graph=graph, threads=threads)
        encode = encoder.encode
        vectors = encode(passages) if backend == "onnx_fp32" else stored_catalogue(artifacts, len(passages))
        runtime = {"onnxruntime": version("onnxruntime"), "transformers": version("transformers")}
    startup_ms = (perf_counter_ns() - start) / 1_000_000
    latency, scores = timed_rankings(encode, queries, vectors, repeats)
    return {
        "model_weight_bytes": sum(path.stat().st_size for path in weights) if weights else None,
        "setup_ms": startup_ms,
        "peak_resident_bytes": peak_resident_bytes(),
        "runtime_versions": runtime,
        **latency,
    }, scores


def prediction_rows(
    scores: np.ndarray, ids: list[str], keys: Iterable[tuple[str, str]],
) -> list[dict]:
    rankings = _top_indices(scores, len(ids))
    return [
        {
            "question_id": question_id,
            "option": option,
            "ranking": [ids[index] for index in indices],
            "scores": [float(row[index]) for index in indices],
        }
        for (question_id, option), row, indices in zip(keys, scores, rankings, strict=True)
    ]


def pairwise_parity(scores: dict[str, np.ndarray], threshold: float) -> list[dict]:
    results = []
    for (ref_name, reference), (comp_name, candidate) in combinations(scores.items(), 2):
        k = min(5, reference.shape[1])
        top_reference, top_candidate = _top_indices(reference, k), _top_indices(candidate, k)
        parity = asdict(ranking_parity(top_reference, top_candidate))
        first_reference, first_candidate = reference.max(axis=1), candidate.max(axis=1)
        results.append({
            "reference": ref_name,
            "candidate": comp_name,
            "distractors": parity["total"],
            "k": k,
            "same_top1": parity["same_top_one"],
            "same_top_k_set": parity["same_top_five"],
            "same_top_k_order": parity["same_order"],
            "mean_top1_score_absolute_delta": float(np.abs(first_reference - first_candidate).mean()),
            "max_score_absolute_delta": float(np.abs(reference - candidate).max()),
            "abstention_decisions_changed_at_threshold": int(np.count_nonzero(
                (first_reference >= threshold) != (first_candidate >= threshold)
            )),
        })
    return results


def execution_environment() -> dict:
    cpu = platform.processor() or None
    if not cpu and sys.platform.startswith("linux"):
        with open("/proc/cpuinfo", encoding="utf-8") as info:
            cpu = next(
                (line.partition(":")[2].strip() for line in info if line.startswith("model name")), None,
            )
    return {"os": platform.platform(), "architecture": platform.machine(), "cpu": cpu, "python": platform.python_version()}
