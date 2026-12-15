"""Calibrate retrieval abstention and score a question-level holdout."""

import hashlib
import json
import math
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from mapa_errores.text import format_query

OPTIONS = "ABCD"
CATEGORIES = ("catalog", "ambiguous", "out_of_catalog", "unlabeled")
Key = tuple[str, str]


@dataclass(frozen=True)
class Reference:
    category: str
    errors: tuple[str, ...] = ()


@dataclass(frozen=True)
class Prediction:
    ranking: tuple[str, ...]
    # Legacy retrieval predictions only have a score for the first result.
    scores: tuple[float, ...] = ()
    status: Literal["ok", "abstain", "error"] = "ok"


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(value) -> str:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def catalog_ids(catalog: dict) -> set[str]:
    ids = [item["id"] for item in catalog["items"]]
    if catalog["version"] != 1 or not ids or len(set(ids)) != len(ids):
        raise ValueError("Expected a version-1 catalogue with unique error IDs")
    return set(ids)


def queries_from_banks(banks: list[dict]) -> dict[Key, str]:
    """Reject duplicate question IDs and content before splitting or scoring."""
    queries = {}
    seen_ids = set()
    seen_content = set()
    for bank in banks:
        if bank["version"] != 1:
            raise ValueError("Expected a version-1 question bank")
        for row in bank["questions"]:
            question_id, answer, options = row["id"], row["answer"], row["options"]
            if not isinstance(question_id, str) or not question_id.strip() or question_id in seen_ids:
                raise ValueError("Question IDs must be nonempty and unique")
            if answer not in set(OPTIONS) or set(options) != set(OPTIONS):
                raise ValueError("Each question must have options A–D and a valid answer")
            stem = row["stem"]
            if not all(isinstance(text, str) and text.strip() for text in [stem, *options.values()]):
                raise ValueError("Question stems and options must be nonempty strings")
            # Detect the same question even when distractor letters or whitespace differ.
            stem_key = normalized_text(stem)
            correct_key = normalized_text(options[answer])
            wrong_keys = sorted(normalized_text(options[letter]) for letter in OPTIONS if letter != answer)
            content = (stem_key, correct_key, *wrong_keys)
            if content in seen_content:
                raise ValueError("Question content must be unique across the bank")
            seen_content.add(content)
            seen_ids.add(question_id)
            for letter in OPTIONS:
                if letter != answer:
                    queries[question_id, letter] = format_query(stem, options[answer], options[letter])
    if not queries:
        raise ValueError("Provide at least one question")
    return queries


def normalized_text(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def queries_digest(queries: dict[Key, str]) -> str:
    return digest([(*key, queries[key]) for key in sorted(queries)])


def reference(category: str, errors: list[str], ids: set[str]) -> Reference:
    if category not in CATEGORIES[:-1] or not isinstance(errors, list):
        raise ValueError("Unknown reference category or invalid errors array")
    if category == "catalog":
        if not 1 <= len(errors) <= 2 or not all(error in ids for error in errors):
            raise ValueError("A catalogue label needs one or two current catalogue IDs")
        if len(set(errors)) != len(errors):
            raise ValueError("Catalogue labels must be distinct")
    elif errors:
        raise ValueError("Ambiguous and out-of-catalogue labels cannot include catalogue IDs")
    return Reference(category, tuple(errors))


def teacher_references(banks: list[dict], ids: set[str]) -> dict[Key, Reference]:
    result = {}
    for bank in banks:
        if bank.get("source") != "teacher":
            raise ValueError("Expected an anonymous teacher export")
        for row in bank["questions"]:
            labels = row["labels"]
            if set(labels) != set(OPTIONS) - {row["answer"]}:
                raise ValueError("Each distractor must have a judgment and the correct option must be excluded")
            for option, value in labels.items():
                key = (row["id"], option)
                if key in result:
                    raise ValueError("Multiple judgments for one distractor require a consensus file")
                result[key] = reference(value["category"], value["errors"], ids)
    return result


def flat_references(data, queries: dict[Key, str], ids: set[str]) -> dict[Key, Reference]:
    """Import flat reference rows, including the existing P5 label convention."""
    rows = data if isinstance(data, list) else data["labels"]
    result = {}
    special = {
        "ambiguo": "ambiguous",
        "fuera del catálogo": "out_of_catalog",
        "fuera_del_catalogo": "out_of_catalog",
    }
    for row in rows:
        key = (row["question_id"], row["option"])
        if key in result or key not in queries:
            raise ValueError("Reference labels must identify unique distractors in the input bank")
        if "category" in row:
            result[key] = reference(row["category"], row["errors"], ids)
        else:
            error = row["error"]
            category = special.get(error, "catalog")
            secondary = row.get("second_error")
            if category != "catalog" and secondary:
                raise ValueError("An unresolved label cannot include a secondary error")
            errors = [value for value in (error, secondary) if value] if category == "catalog" else []
            result[key] = reference(category, errors, ids)
    return result


def split_queries(
    queries: dict[Key, str], split: dict | None, seed: int, calibration_fraction: float,
) -> tuple[set[str], set[str]]:
    questions = {question_id for question_id, _ in queries}
    if len(questions) < 2:
        raise ValueError("Calibration and holdout each need at least one question")
    if split is None:
        if not 0 < calibration_fraction < 1:
            raise ValueError("Calibration fraction must be between zero and one")
        ordered = sorted(questions, key=lambda question_id: (digest([seed, question_id]), question_id))
        count = min(len(ordered) - 1, max(1, round(len(ordered) * calibration_fraction)))
        return set(ordered[:count]), set(ordered[count:])
    dev, test = split["dev"], split["test"]
    calibration, holdout = set(dev), set(test)
    if len(calibration) != len(dev) or len(holdout) != len(test) or calibration & holdout:
        raise ValueError("The split contains duplicate or overlapping question IDs")
    if not questions <= calibration | holdout:
        raise ValueError("The split must assign every input question")
    calibration &= questions
    holdout &= questions
    if not calibration or not holdout:
        raise ValueError("Calibration and holdout each need at least one input question")
    return calibration, holdout


def load_predictions(
    data: dict, queries: dict[Key, str], ids: set[str], catalog_hash: str, *, llm: bool = False,
) -> dict[Key, Prediction]:
    if data["version"] != 1 or data["catalog_sha256"] != catalog_hash or data["queries_sha256"] != queries_digest(queries):
        raise ValueError("Prediction file does not match this question bank and catalogue")
    result = {}
    for row in data["rows"]:
        key = (row["question_id"], row["option"])
        if key in result or key not in queries:
            raise ValueError("Predictions must identify unique distractors in the input bank")
        status = row.get("status", "ok")
        ranking = row.get("ranking", [])
        if status not in {"ok", "abstain", "error"} or (not llm and status != "ok"):
            raise ValueError("Invalid prediction status")
        if not isinstance(ranking, list) or not all(error in ids for error in ranking):
            raise ValueError("Rankings must contain current catalogue IDs")
        if len(set(ranking)) != len(ranking) or (status == "ok") != bool(ranking):
            raise ValueError("Successful predictions require distinct ranked IDs")
        scores = []
        if not llm:
            scores = row.get("scores", [row.get("score")])
            if not isinstance(scores, list) or ("scores" in row and len(scores) != len(ranking)):
                raise ValueError("Retrieval scores must match the ranking")
            if any(type(score) not in (int, float) or not -1 <= score <= 1 for score in scores):
                raise ValueError("Retrieval predictions require cosine scores in [-1, 1]")
            if scores != sorted(scores, reverse=True):
                raise ValueError("Retrieval scores must be sorted in descending order")
        result[key] = Prediction(tuple(ranking), tuple(scores), status)
    if result.keys() != queries.keys():
        raise ValueError("Prediction file must include every distractor (LLM errors may be explicit rows)")
    return result


def recorded_predictions(
    bank: dict, queries: dict[Key, str], ids: set[str], floor: float,
) -> dict[Key, Prediction]:
    result = {}
    for question in bank["questions"]:
        tags = question["tags"]
        if set(tags) != set(OPTIONS) - {question["answer"]}:
            raise ValueError("Recorded tags must include every distractor")
        for option, values in tags.items():
            ranking = tuple(tag["error"] for tag in values)
            scores = [tag["score"] for tag in values]
            if (
                len(set(ranking)) != len(ranking)
                or not all(tag["source"] == "model" and tag["error"] in ids for tag in values)
                or any(not floor <= score <= 1 for score in scores)
                or scores != sorted(scores, reverse=True)
            ):
                raise ValueError("Expected sorted model tags from the declared score floor")
            result[question["id"], option] = Prediction(ranking, tuple(scores))
    if result.keys() != queries.keys():
        raise ValueError("Recorded tags must cover the input bank")
    return result


def ratio(numerator: int | None, denominator: int) -> float | None:
    return numerator / denominator if numerator is not None and denominator else None


def accepted(prediction: Prediction, threshold: float | None) -> bool:
    if prediction.status != "ok" or not prediction.ranking:
        return False
    return threshold is None or (bool(prediction.scores) and prediction.scores[0] >= threshold)


def summarize(
    keys: list[Key], references: dict[Key, Reference], predictions: dict[Key, Prediction],
    threshold: float | None, *, ranked_depth: int = 3,
) -> dict:
    count = len(keys)
    complete = [key for key in keys if predictions[key].status != "error"]
    available = [key for key in complete if accepted(predictions[key], threshold)]
    adjudicated = [key for key in available if key in references]
    catalog_keys = [key for key in keys if key in references and references[key].category == "catalog"]
    accepted_catalog = [key for key in available if key in references and references[key].category == "catalog"]
    top1_hits = sum(predictions[key].ranking[0] in references[key].errors for key in accepted_catalog)
    topk_hits = 0
    for key in accepted_catalog:
        prediction = predictions[key]
        ranking = prediction.ranking[:ranked_depth]
        if threshold is not None:
            scores = prediction.scores[:ranked_depth]
            if len(scores) < len(ranking):
                # A top-1-only export cannot determine which other candidates were shown.
                topk_hits = None
                break
            ranking = tuple(error for error, score in zip(ranking, scores, strict=True) if score >= threshold)
        topk_hits += any(error in references[key].errors for error in ranking)
    return {
        "distractors": count,
        "questions": len({key[0] for key in keys}),
        "answered": len(available),
        "abstained": len(complete) - len(available),
        "failed": count - len(complete),
        "coverage": ratio(len(available), count),
        "abstention_rate": ratio(len(complete) - len(available), count),
        "catalog_answered": len(accepted_catalog),
        "catalog_distractors": len(catalog_keys),
        "adjudicated_answers": len(adjudicated),
        "top1_hits": top1_hits,
        "top3_hits": topk_hits,
        "supported_top1_precision": ratio(top1_hits, len(adjudicated)),
        "answered_catalog_top1": ratio(top1_hits, len(accepted_catalog)),
        "answered_catalog_top3": ratio(topk_hits, len(accepted_catalog)),
        "catalog_top1": ratio(top1_hits, len(catalog_keys)),
        "catalog_top3": ratio(topk_hits, len(catalog_keys)),
    }


def by_category(keys, references, predictions, threshold) -> dict:
    buckets = {category: [] for category in CATEGORIES}
    for key in keys:
        buckets[references.get(key, Reference("unlabeled")).category].append(key)
    return {
        "overall": summarize(keys, references, predictions, threshold),
        "categories": {
            name: summarize(group, references, predictions, threshold)
            for name, group in buckets.items()
        },
    }


def sweep(
    predictions: dict[Key, Prediction], references: dict[Key, Reference],
    calibration: set[str], holdout: set[str], thresholds: list[float],
    minimum_precision: float, minimum_answers: int, baseline_threshold: float,
) -> dict:
    if not 0 <= minimum_precision <= 1 or minimum_answers < 1:
        raise ValueError("The supported precision target must be in [0, 1] and minimum answers positive")
    if not thresholds or not all(math.isfinite(value) and -1 <= value <= 1 for value in [*thresholds, baseline_threshold]):
        raise ValueError("Thresholds must be finite cosine scores in [-1, 1]")
    calibration_keys = sorted(key for key in predictions if key[0] in calibration)
    holdout_keys = sorted(key for key in predictions if key[0] in holdout)
    curve = [
        {"threshold": threshold, **by_category(calibration_keys, references, predictions, threshold)}
        for threshold in sorted(set(thresholds))
    ]
    feasible = [
        point for point in curve
        if point["overall"]["adjudicated_answers"] >= minimum_answers
        and point["overall"]["supported_top1_precision"] >= minimum_precision
    ]
    chosen = max(feasible, key=lambda point: (
        point["overall"]["adjudicated_answers"], point["overall"]["supported_top1_precision"], point["threshold"],
    ), default=None)
    selected = chosen["threshold"] if chosen is not None else None
    return {
        "criteria": {"minimum_supported_top1_precision": minimum_precision, "minimum_adjudicated_answers": minimum_answers},
        "calibration": curve,
        "selected_threshold": selected,
        "holdout": by_category(holdout_keys, references, predictions, selected) if chosen is not None else None,
        "holdout_at_baseline": {
            "threshold": baseline_threshold,
            **by_category(holdout_keys, references, predictions, baseline_threshold),
        },
    }


def compare_llm(keys, references, predictions, llm, threshold) -> dict:
    completed = [key for key in keys if llm[key].status != "error"]
    comparable = [key for key in completed if key in references and references[key].category == "catalog"]

    def correct(key, system, gate):
        return accepted(system[key], gate) and system[key].ranking[0] in references[key].errors

    fixed = lost = 0
    for key in comparable:
        before, after = correct(key, predictions, threshold), correct(key, llm, None)
        fixed += after and not before
        lost += before and not after
    return {
        "attempted": len(keys),
        "backend_errors": len(keys) - len(completed),
        "llm_all_attempts": by_category(keys, references, llm, None),
        "llm_paired": by_category(completed, references, llm, None),
        "retrieval_paired": by_category(completed, references, predictions, threshold),
        "catalog_top1_fixed": fixed,
        "catalog_top1_lost": lost,
        "catalog_top1_delta_paired": ratio(fixed - lost, len(comparable)),
    }
