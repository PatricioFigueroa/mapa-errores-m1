"""Prepare natural retrieval shortlists and compare a selector against the same ranked list."""

import hashlib
import json

from mapa_errores.text import format_query


def catalog_digest(catalog):
    """Hash of every catalogue entry, so a run cannot pair a shortlist with an edited catalogue."""
    entries = sorted(catalog, key=lambda e: str(e["id"]))
    return hashlib.sha256(json.dumps(entries, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def shortlist_tasks(tasks, catalog, retriever, retriever_name, k):
    if k < 1 or not tasks or not catalog:
        raise ValueError("Provide tasks, a nonempty catalogue and a positive shortlist size")
    ids = [entry["id"] for entry in catalog]
    if len(set(ids)) != len(ids):
        raise ValueError("Catalogue ids must be unique")
    retriever.fit([entry["name"] for entry in catalog])
    queries = [format_query(t["stem"], t["options"][t["answer"]], t["options"][t["chosen"]]) for t in tasks]
    ranking, _ = retriever.rank(queries, k=min(k, len(ids)))
    digest = catalog_digest(catalog)
    prepared = []
    for task, indices in zip(tasks, ranking, strict=True):
        candidates = [ids[i] for i in indices]
        row = {**task, "candidates": candidates, "retriever": retriever_name, "catalog_sha": digest}
        row.pop("gold_inserted", None)  # input may come from the original conditional pilot
        prepared.append(row)
    return prepared


def paired_counts(rows):
    """Micro counts over task-repetitions. Backend failures have a separate denominator."""
    counts = {"attempts": 0, "backend_errors": 0, "completed": 0, "recovered": 0, "baseline_hits": 0,
              "selector_hits": 0, "fixed": 0, "broken": 0}
    for row in rows:
        counts["attempts"] += 1
        if row["status"] == "error":
            counts["backend_errors"] += 1
            continue
        pair = row["retrieval"]
        baseline = pair["top1_hit"]
        selector = bool(row["grade"]["correct_any"])
        counts["completed"] += 1
        counts["recovered"] += pair["recovered"]
        counts["baseline_hits"] += baseline
        counts["selector_hits"] += selector
        counts["fixed"] += selector and not baseline
        counts["broken"] += baseline and not selector
    return counts
