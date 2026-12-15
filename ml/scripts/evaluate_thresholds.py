"""Sweep retrieval thresholds on calibration questions and score a frozen holdout."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mapa_errores.thresholds import (
    catalog_ids,
    compare_llm,
    flat_references,
    load_predictions,
    queries_digest,
    queries_from_banks,
    read_json,
    recorded_predictions,
    split_queries,
    sweep,
    teacher_references,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    bank_input = parser.add_mutually_exclusive_group(required=True)
    bank_input.add_argument("--bank", type=Path)
    bank_input.add_argument("--teacher", type=Path, action="append", help="Anonymous export; may be repeated")
    parser.add_argument("--labels", type=Path, help="Optional flat reference file for --bank")
    parser.add_argument("--label-source", choices=("silver", "teacher", "fixture"), help="Provenance of --labels")
    prediction_input = parser.add_mutually_exclusive_group(required=True)
    prediction_input.add_argument("--predictions", type=Path)
    prediction_input.add_argument("--recorded-floor", type=float, help="Read already thresholded model tags from --bank")
    parser.add_argument("--llm", type=Path, help="Optional saved LLM outputs for the same distractors")
    parser.add_argument("--split", type=Path, help="Question IDs in separate dev and test arrays")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--calibration-fraction", type=float, default=0.5)
    parser.add_argument("--thresholds", type=float, nargs="+")
    parser.add_argument("--baseline-threshold", type=float, default=0.32)
    parser.add_argument("--minimum-precision", type=float, default=0.6)
    parser.add_argument("--minimum-answers", type=int, default=10)
    parser.add_argument("--out", type=Path, help="Aggregate-only JSON output (defaults to stdout)")
    args = parser.parse_args()
    if bool(args.labels) != bool(args.label_source) or (args.labels and not args.bank):
        parser.error("--labels requires --bank and --label-source")
    if args.recorded_floor is not None and (not args.bank or args.labels or args.llm):
        parser.error("--recorded-floor is a coverage-only mode requiring --bank")

    try:
        report = evaluate(args)
    except (KeyError, TypeError, ValueError, OSError) as error:
        parser.error(str(error))
    output = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(output, encoding="utf-8")
    else:
        print(output, end="")


def evaluate(args) -> dict:
    banks = [read_json(path) for path in args.teacher or [args.bank]]
    ids = catalog_ids(read_json(args.catalog))
    catalog_hash = hashlib.sha256(args.catalog.read_bytes()).hexdigest()
    queries = queries_from_banks(banks)
    calibration, holdout = split_queries(
        queries, read_json(args.split) if args.split else None, args.seed, args.calibration_fraction,
    )
    if args.teacher:
        references = teacher_references(banks, ids)
    elif args.labels:
        references = flat_references(read_json(args.labels), queries, ids)
    else:
        references = {}

    baseline = args.baseline_threshold
    thresholds = args.thresholds or [baseline, *(value / 100 for value in range(0, 101, 5))]
    if args.recorded_floor is not None:
        floor = args.recorded_floor
        if not -1 <= floor <= baseline or (args.thresholds and min(thresholds) < floor):
            raise ValueError("A recorded run cannot evaluate thresholds below the original score floor")
        thresholds = [value for value in thresholds if value >= floor]
        predictions = recorded_predictions(banks[0], queries, ids, floor)
        prediction_source = "recorded_model_tags"
    else:
        data = read_json(args.predictions)
        predictions = load_predictions(data, queries, ids, catalog_hash)
        prediction_source = data["source"]
    report = {
        "version": 1,
        "catalog_sha256": catalog_hash,
        "queries_sha256": queries_digest(queries),
        "reference_source": "teacher" if args.teacher else args.label_source,
        "prediction_source": prediction_source,
        "recorded_floor": args.recorded_floor,
        "split": {
            "method": "question_ids" if args.split else "seeded_question_id_hash",
            "seed": None if args.split else args.seed,
            "calibration_fraction_requested": None if args.split else args.calibration_fraction,
        },
        **sweep(predictions, references, calibration, holdout, thresholds,
                args.minimum_precision, args.minimum_answers, baseline),
    }
    if args.llm:
        data = read_json(args.llm)
        llm = load_predictions(data, queries, ids, catalog_hash, llm=True)
        threshold = report["selected_threshold"]
        retrieval_threshold = baseline if threshold is None else threshold
        keys = sorted(key for key in queries if key[0] in holdout)
        report["paired_llm_holdout"] = {
            "source": data["source"],
            "retrieval_threshold": retrieval_threshold,
            **compare_llm(keys, references, predictions, llm, retrieval_threshold),
        }
    return report


if __name__ == "__main__":
    main()
