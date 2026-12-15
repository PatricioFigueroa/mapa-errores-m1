import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mapa_errores.thresholds import (
    Prediction,
    Reference,
    compare_llm,
    flat_references,
    load_predictions,
    queries_digest,
    queries_from_banks,
    recorded_predictions,
    split_queries,
    summarize,
    sweep,
    teacher_references,
)

ROOT = Path(__file__).resolve().parents[2]


def teacher_export():
    questions = [{
        "id": label, "stem": f"Preguntas {label}", "answer": "A",
        "options": {"A": "1", "B": "2", "C": "3", "D": "4"},
        "labels": {
            "B": {"category": "catalog", "errors": ["E001", "E002"]},
            "C": {"category": "ambiguous", "errors": []},
            "D": {"category": "out_of_catalog", "errors": []},
        },
    } for label in ("cal", "hold")]
    return {"version": 1, "source": "teacher", "questions": questions}


def test_teacher_export_keeps_two_ordered_labels_and_unresolved_categories():
    export = teacher_export()
    queries = queries_from_banks([export])
    refs = teacher_references([export], {"E001", "E002"})
    assert set(queries) == set(refs)
    assert refs["cal", "B"] == Reference("catalog", ("E001", "E002"))
    assert refs["cal", "C"] == Reference("ambiguous")
    assert refs["cal", "D"] == Reference("out_of_catalog")
    assert queries["cal", "B"] == "query: Wrong answer: 2\nCorrect answer: 1\nQuestion: Preguntas cal"


def test_teacher_export_rejects_missing_options_unknown_labels_and_duplicates():
    export = teacher_export()
    export["questions"][0]["labels"].pop("D")
    with pytest.raises(ValueError, match="Each distractor"):
        teacher_references([export], {"E001", "E002"})
    with pytest.raises(ValueError, match="current catalogue"):
        teacher_references([teacher_export()], {"E001"})
    with pytest.raises(ValueError, match="unique"):
        queries_from_banks([export, export])

    export = teacher_export()
    export["questions"][1]["stem"] = " Preguntas  cal "
    export["questions"][1]["options"] = {"A": "4", "B": "3", "C": "2", "D": "1"}
    export["questions"][1]["answer"] = "D"
    with pytest.raises(ValueError, match="content"):
        queries_from_banks([export])


def test_partial_silver_rows_do_not_infer_out_of_catalog_labels():
    queries = queries_from_banks([teacher_export()])
    rows = [{"question_id": "cal", "option": "B", "error": "E002"}]
    assert flat_references(rows, queries, {"E001", "E002"}) == {
        ("cal", "B"): Reference("catalog", ("E002",)),
    }


def test_split_is_question_level_stable_and_rejects_explicit_leakage():
    queries = queries_from_banks([teacher_export()])
    ordered = split_queries(queries, None, 0, 0.5)
    assert ordered == split_queries(dict(reversed(list(queries.items()))), None, 0, 0.5)
    assert not ordered[0] & ordered[1]
    with pytest.raises(ValueError, match="overlapping"):
        split_queries(queries, {"dev": ["cal"], "test": ["cal", "hold"]}, 0, 0.5)
    with pytest.raises(ValueError, match="assign"):
        split_queries(queries, {"dev": ["cal"], "test": []}, 0, 0.5)


def test_selection_uses_only_calibration_and_counts_abstention_by_category():
    refs = teacher_references([teacher_export()], {"E001", "E002"})
    predictions = {
        ("cal", "B"): Prediction(("E002",), (0.8,)),
        ("cal", "C"): Prediction(("E001",), (0.5,)),
        ("cal", "D"): Prediction(("E001",), (0.3,)),
        ("hold", "B"): Prediction(("E001",), (0.5,)),
        ("hold", "C"): Prediction(("E001",), (0.3,)),
        ("hold", "D"): Prediction(("E001",), (0.4,)),
    }
    report = sweep(predictions, refs, {"cal"}, {"hold"}, [0.3, 0.5, 0.8], 0.6, 1, 0.32)
    assert report["selected_threshold"] == 0.8
    assert report["calibration"][1]["overall"]["supported_top1_precision"] == 0.5
    assert report["calibration"][1]["categories"]["ambiguous"]["coverage"] == 1.0
    assert report["calibration"][1]["categories"]["out_of_catalog"]["abstention_rate"] == 1.0
    assert report["holdout"]["categories"]["catalog"]["coverage"] == 0.0
    assert report["holdout"]["overall"]["supported_top1_precision"] is None
    assert report["holdout_at_baseline"]["overall"]["coverage"] == 2 / 3
    assert report["holdout_at_baseline"]["overall"]["catalog_top1"] == 1.0

    changed = {**predictions, ("hold", "B"): Prediction(("E002",), (0.95,))}
    report_changed = sweep(changed, refs, {"cal"}, {"hold"}, [0.3, 0.5, 0.8], 0.6, 1, 0.32)
    assert report_changed["calibration"] == report["calibration"]
    assert report_changed["selected_threshold"] == report["selected_threshold"]
    assert report_changed["holdout"]["overall"]["catalog_top1"] == 1.0
    insufficient = sweep(changed, refs, {"cal"}, {"hold"}, [0.3, 0.5, 0.8], 0.6, 2, 0.32)
    assert insufficient["selected_threshold"] is None
    assert insufficient["holdout"] is None


def retrieval_data(**score_fields):
    key = ("cal", "B")
    queries = {key: "question"}
    ranking = ["E001", "E002", "E003", "E004"]
    data = {
        "version": 1,
        "catalog_sha256": "hash",
        "queries_sha256": queries_digest(queries),
        "rows": [{"question_id": key[0], "option": key[1], "ranking": ranking, **score_fields}],
    }
    return data, queries, set(ranking)


def test_top_three_only_counts_candidates_at_or_above_the_threshold():
    data, queries, ids = retrieval_data(scores=[0.8, 0.5, 0.3, 0.2])
    predictions = load_predictions(data, queries, ids, "hash")
    keys = list(queries)
    refs = {keys[0]: Reference("catalog", ("E002",))}
    at_cutoff = summarize(keys, refs, predictions, 0.5)
    above_cutoff = summarize(keys, refs, predictions, 0.51)
    assert at_cutoff["coverage"] == above_cutoff["coverage"] == 1.0
    assert at_cutoff["catalog_top1"] == above_cutoff["catalog_top1"] == 0.0
    assert at_cutoff["top3_hits"] == 1
    assert at_cutoff["answered_catalog_top3"] == 1.0
    assert above_cutoff["top3_hits"] == 0
    assert above_cutoff["catalog_top3"] == 0.0
    fourth_only = {keys[0]: Reference("catalog", ("E004",))}
    assert summarize(keys, fourth_only, predictions, 0.0)["top3_hits"] == 0


def test_legacy_top_one_scores_leave_unmeasurable_top_three_metrics_empty():
    data, queries, ids = retrieval_data(score=0.8)
    predictions = load_predictions(data, queries, ids, "hash")
    keys = list(queries)
    refs = {keys[0]: Reference("catalog", ("E002",))}
    report = summarize(keys, refs, predictions, 0.32)
    assert report["answered"] == 1
    assert report["catalog_top1"] == 0.0
    assert report["top3_hits"] is None
    assert report["answered_catalog_top3"] is None
    assert report["catalog_top3"] is None
    assert summarize(keys, refs, predictions, 0.9)["catalog_top3"] == 0.0


@pytest.mark.parametrize("scores, message", [
    ([0.8], "match the ranking"),
    ([0.8, 0.5, True, 0.2], "cosine scores"),
    ([0.8, 0.5, 0.3, float("nan")], "cosine scores"),
    ([0.8, 0.9, 0.3, 0.2], "descending order"),
])
def test_retrieval_score_arrays_are_validated(scores, message):
    data, queries, ids = retrieval_data(scores=scores)
    with pytest.raises(ValueError, match=message):
        load_predictions(data, queries, ids, "hash")


def test_llm_is_paired_only_on_completed_attempts_and_separates_errors():
    ids = {"E001", "E002", "E003"}
    bank = teacher_export()
    queries = queries_from_banks([bank])
    refs = teacher_references([bank], ids)
    llm_data = {
        "version": 1,
        "catalog_sha256": "hash",
        "queries_sha256": queries_digest(queries),
        "rows": [{
            "question_id": q, "option": letter,
            "status": {"B": "ok", "C": "abstain", "D": "error"}[letter],
            "ranking": ["E002", "E003"] if letter == "B" else [],
        } for q, letter in queries],
    }
    llm = load_predictions(llm_data, queries, ids, "hash", llm=True)
    retrieval = dict.fromkeys(queries, Prediction(("E003", "E002"), (0.4, 0.2)))
    result = compare_llm([key for key in queries if key[0] == "hold"], refs, retrieval, llm, 0.32)
    assert result["catalog_top1_delta_paired"] == 1.0
    assert result["backend_errors"] == 1
    assert result["llm_all_attempts"]["overall"]["abstained"] == 1
    assert result["llm_paired"]["overall"]["distractors"] == 2
    assert result["llm_paired"]["overall"]["catalog_top3"] == 1.0
    assert result["retrieval_paired"]["overall"]["distractors"] == 2
    assert result["retrieval_paired"]["overall"]["catalog_top3"] == 0.0
    with pytest.raises(ValueError, match="does not match"):
        load_predictions(llm_data, queries, ids, "other_hash", llm=True)
    llm_data["rows"].pop()
    with pytest.raises(ValueError, match="every distractor"):
        load_predictions(llm_data, queries, ids, "hash", llm=True)


def test_published_tags_coverage_cli_omits_unobserved_quality_and_retains_frozen_holdout():
    bank = json.loads((ROOT / "demo-artifacts/bank.json").read_text(encoding="utf-8"))
    catalog_path = ROOT / "demo-artifacts/catalog.json"
    ids = {row["id"] for row in json.loads(catalog_path.read_text(encoding="utf-8"))["items"]}
    stored = recorded_predictions(bank, queries_from_banks([bank]), ids, 0.32)
    assert sum(bool(row.scores) for row in stored.values()) == 6
    assert all(len(row.scores) == len(row.ranking) for row in stored.values())
    result = subprocess.run([
        sys.executable, str(ROOT / "ml/scripts/evaluate_thresholds.py"),
        "--catalog", str(catalog_path), "--bank", str(ROOT / "demo-artifacts/bank.json"),
        "--recorded-floor", "0.32", "--thresholds", "0.32", "0.45",
    ], capture_output=True, text=True, check=True)
    report = json.loads(result.stdout)
    assert report["catalog_sha256"] == hashlib.sha256(catalog_path.read_bytes()).hexdigest()
    assert report["selected_threshold"] is None
    assert report["calibration"][0]["overall"]["answered"] == 3
    assert report["calibration"][1]["overall"]["answered"] == 2
    assert report["holdout_at_baseline"]["overall"]["distractors"] == 9
    assert report["holdout_at_baseline"]["overall"]["answered"] == 3
    assert report["holdout_at_baseline"]["overall"]["supported_top1_precision"] is None
