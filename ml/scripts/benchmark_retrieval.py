"""Benchmark local CPU ONNX retrieval and optional full-precision backends."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mapa_errores.thresholds import (
    catalog_ids,
    queries_digest,
    queries_from_banks,
    read_json,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True, help="Browser artifacts with quantized ONNX and catalog.f32")
    bank_input = parser.add_mutually_exclusive_group(required=True)
    bank_input.add_argument("--bank", type=Path)
    bank_input.add_argument("--teacher", type=Path, action="append", help="Anonymous export; may be repeated")
    parser.add_argument("--pytorch", type=Path, help="Original local Sentence Transformers checkpoint")
    parser.add_argument("--onnx-fp32", type=Path, help="Full-precision graph exported from the same checkpoint")
    parser.add_argument("--threshold", type=float, help="Defaults to the artifact manifest threshold")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--out", type=Path, help="Aggregate-only JSON output (defaults to stdout)")
    parser.add_argument("--rankings-out", type=Path, help="Optional folder for private per-distractor predictions")
    parser.add_argument("--worker", choices=("pytorch_fp32", "onnx_fp32", "onnx_quantized"), help=argparse.SUPPRESS)
    parser.add_argument("--worker-output", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if min(args.repeats, args.threads) < 1:
        parser.error("Use at least one repeat and one CPU thread")
    if args.pytorch and not args.pytorch.is_dir():
        parser.error("--pytorch must be an existing local checkpoint directory")
    if args.onnx_fp32 and not args.onnx_fp32.is_file():
        parser.error("--onnx-fp32 must be an existing graph")
    if args.onnx_fp32 and args.onnx_fp32.resolve() == (args.artifacts / "model/onnx/model_quantized.onnx").resolve():
        parser.error("Use the full-precision export for --onnx-fp32")
    try:
        queries = queries_from_banks([read_json(path) for path in args.teacher or [args.bank]])
        if args.worker:
            run_worker(args, list(queries.values()))
        else:
            run_benchmark(args, queries)
    except (KeyError, TypeError, ValueError, OSError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


def run_worker(args, queries) -> None:
    import numpy as np
    from mapa_errores.retrieval_benchmark import benchmark_backend

    profile, scores = benchmark_backend(
        args.worker, args.artifacts, queries, args.repeats, args.threads, args.pytorch, args.onnx_fp32,
    )
    write_json(args.worker_output.with_suffix(".json"), profile)
    np.save(args.worker_output, scores, allow_pickle=False)


def run_benchmark(args, queries) -> None:
    import numpy as np
    from mapa_errores.browser_export import _top_indices
    from mapa_errores.retrieval_benchmark import execution_environment, pairwise_parity

    catalog_path = args.artifacts / "catalog.json"
    catalog = read_json(catalog_path)
    catalog_ids(catalog)
    ids = [item["id"] for item in catalog["items"]]
    catalog_hash = hashlib.sha256(catalog_path.read_bytes()).hexdigest()
    manifest = read_json(args.artifacts / "manifest.json")
    threshold = args.threshold if args.threshold is not None else manifest["threshold"]
    if not -1 <= threshold <= 1:
        raise ValueError("The benchmark threshold must be in [-1, 1]")
    backends = []
    if args.pytorch:
        backends.append("pytorch_fp32")
    if args.onnx_fp32:
        backends.append("onnx_fp32")
    backends.append("onnx_quantized")
    profiles, scores = {}, {}
    thread_count = str(args.threads)
    env = {
        **os.environ,
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "OPENBLAS_NUM_THREADS": thread_count,
        "MKL_NUM_THREADS": thread_count,
        "OMP_NUM_THREADS": thread_count,
        "TOKENIZERS_PARALLELISM": "false",
    }
    with TemporaryDirectory(prefix="mapa-retrieval-bench-") as directory:
        for backend in backends:
            output = Path(directory) / (backend + ".npy")
            command = [sys.executable, __file__, *sys.argv[1:], "--worker", backend, "--worker-output", str(output)]
            subprocess.run(command, check=True, env=env, stdout=sys.stderr)
            profiles[backend] = read_json(output.with_suffix(".json"))
            scores[backend] = np.load(output, allow_pickle=False)

    query_hash = queries_digest(queries)
    if args.rankings_out:
        for backend, matrix in scores.items():
            ranking = _top_indices(matrix, len(ids))
            rows = [
                {
                    "question_id": key[0],
                    "option": key[1],
                    "score": float(matrix[row, indices[0]]),
                    "ranking": [ids[index] for index in indices],
                }
                for row, (key, indices) in enumerate(zip(queries, ranking, strict=True))
            ]
            write_json(args.rankings_out / (backend + ".json"), {
                "version": 1,
                "source": backend,
                "catalog_sha256": catalog_hash,
                "queries_sha256": query_hash,
                "rows": rows,
            })
    report = {
        "version": 1,
        "model_id": manifest["model_id"],
        "runtime": execution_environment(),
        "catalog_sha256": catalog_hash,
        "queries_sha256": query_hash,
        "questions": len({key[0] for key in queries}),
        "distractors": len(queries),
        "catalog_entries": len(ids),
        "repeats": args.repeats,
        "threads": args.threads,
        "threshold": threshold,
        "backends": profiles,
        "parity": pairwise_parity(scores, threshold),
    }
    if args.out:
        write_json(args.out, report)
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
