"""Benchmark tasks from the Eedi data (local only; never commit the output).

    uv run python -m mapa_errores.bench_eedi --data ../data/eedi --out ../data/eedi/bench

Writes tasks.jsonl and catalog.json for mapa_errores.bench. Each misconception gets an area
(number, algebra, geometry-data) from the subjects of the questions it labels; each task gets
a shortlist of candidates: the gold one, some from its own area and some from the others, so
the router (v1) and the skill choice (v2) matter. The full catalogue (2,587 names) does not
fit one prompt.
"""

import argparse
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

import pandas as pd

from mapa_errores.data import load_pairs
from mapa_errores.retrieve import BM25Retriever
from mapa_errores.split import assign_folds

# shortcut: keyword rules on SubjectName, checked in this order; a few subjects land in the
# wrong area. Good enough to split knowledge three ways; refine if a result depends on it.
AREAS = [
    # statistics and graphs of data first, so "Bar Graphs" or "Time Series and Line Graphs" are not algebra
    ("geometry-data", (r"Bar|Pie|Pictogram|Time Series|Real Life Graphs|Frequency|Data|Average|Range|Probability"
                       r"|Events|Venn|Tree")),
    ("algebra", (r"Equation|Expression|Sequence|Function|Quadratic|Bracket|Factoris|Formula|Substitution|Algebra"
                r"|Inequalit|Simultaneous|Gradient|Line|Linear|Indices|Cubics|Exponentials|Completing|Two Squares"
                r"|Multiplying Terms|Like Terms|Trial and Improvement|Graph|Proof")),
    ("geometry-data", (r"Area|Angle|Shape|Reflection|Rotation|Translation|Volume|Quadrilateral|Polygon|Triangle|Net"
                      r"|Perimeter|Circle|Symmetry|3D|2D|Co-ordinate|Bearing|Construct|Congruen|Prism|Enlargement"
                      r"|Scale Factor|Units|Time|Pythagoras|SOHCAHTOA|Trigonometric|Missing Lengths|Measuring")),
]


def area_of(subject: str) -> str:
    return next((name for name, pattern in AREAS if re.search(pattern, subject)), "number")


def build(train: pd.DataFrame, mapping: pd.DataFrame, n_candidates: int = 21, seed: int = 0,
          negatives: str = "bm25", one_per_question: bool = False,
          held_out: set[int] | None = None) -> tuple[list, list]:
    """held_out: question ids of one evaluation fold. Tasks then come only from those questions, the
    catalogue keeps every misconception (not just the labelled ones) and areas are voted by the other
    questions, so neither the catalogue nor its groups reveal the evaluated labels."""
    rows = []
    for q in train.itertuples(index=False):
        options = {k: str(getattr(q, f"Answer{k}Text")) for k in "ABCD"}
        for k in "ABCD":
            mid = getattr(q, f"Misconception{k}Id")
            if k == q.CorrectAnswer or pd.isna(mid):
                continue
            rows.append({"id": f"Q{q.QuestionId}-{k}", "area": area_of(q.SubjectName), "stem": q.QuestionText,
                         "options": options, "answer": q.CorrectAnswer, "chosen": k, "gold": f"M{int(mid)}"})

    def question(r: dict) -> int:
        return int(r["id"].rsplit("-", 1)[0][1:])

    votes: dict[str, Counter] = {}
    for r in rows:
        if held_out is None or question(r) not in held_out:
            votes.setdefault(r["gold"], Counter())[r["area"]] += 1
    names = {f"M{m.MisconceptionId}": m.MisconceptionName for m in mapping.itertuples(index=False)}
    ids = sorted(votes if held_out is None else names, key=lambda m: int(m[1:]))
    catalog = [{"id": mid, "name": names[mid]} | ({"topic": votes[mid].most_common(1)[0][0]} if mid in votes else {})
               for mid in ids]
    voted = [e for e in catalog if "topic" in e]
    unvoted = [e for e in catalog if "topic" not in e]
    if unvoted:  # shortcut: area of the most similar voted name by BM25; a learned area model would do better
        retriever = BM25Retriever()
        retriever.fit([e["name"] for e in voted])
        nearest, _ = retriever.rank([e["name"] for e in unvoted], k=1)
        for e, (i,) in zip(unvoted, nearest, strict=True):
            e["topic"] = voted[i]["topic"]
    for e in catalog:
        e["group"] = e["topic"]
    if held_out is not None:
        rows = [r for r in rows if question(r) in held_out]
    by_area: dict[str, list[str]] = {}
    for e in catalog:
        by_area.setdefault(e["group"], []).append(e["id"])

    if one_per_question:  # independent tasks: one labeled distractor per question, picked at random
        by_question: dict[str, list[dict]] = {}
        for r in rows:
            by_question.setdefault(r["id"].rsplit("-", 1)[0], []).append(r)
        rows = [random.Random(f"{seed}-{q}").choice(rs) for q, rs in by_question.items()]

    shortlists = (_bm25_shortlists if negatives == "bm25" else _random_shortlists)(rows, catalog, by_area,
                                                                                  n_candidates, seed)
    tasks = []
    for r, (picked, inserted) in zip(rows, shortlists, strict=True):
        tasks.append({**{k: v for k, v in r.items() if k != "area"}, "topic": r["area"], "context": "",
                      "golds": [r["gold"]], "gold_inserted": inserted,
                      "candidates": sorted(picked, key=lambda m: int(m[1:]))})
    return tasks, catalog


def _random_shortlists(rows, catalog, by_area, n, seed):
    """The same number of candidates from every area, the gold one counted in its own, so the
    make-up of the shortlist says nothing about where the answer is. Easy: random negatives rarely
    look like the answer (the first pilot hit a ceiling with them)."""
    per_area = n // len(by_area)
    gold_area = {e["id"]: e["group"] for e in catalog}
    for r in rows:
        rng = random.Random(f"{seed}-{r['id']}")
        picked = [r["gold"]]
        for area, ids in sorted(by_area.items()):
            pool = [m for m in ids if m != r["gold"]]
            picked += rng.sample(pool, min(per_area - (area == gold_area[r["gold"]]), len(pool)))
        yield picked, False


def _bm25_shortlists(rows, catalog, by_area, n, seed):
    """Hard negatives: the top n catalogue names by BM25 against the question and both answers,
    blind to the label. When the gold one is not among them it replaces the last and the task is
    marked gold_inserted, so results can be read with and without those tasks."""
    retriever = BM25Retriever()
    retriever.fit([e["name"] for e in catalog])
    queries = [f"{r['options'][r['chosen']]} {r['options'][r['answer']]} {r['stem']}" for r in rows]
    top, _ = retriever.rank(queries, k=n)
    for r, idx in zip(rows, top, strict=True):
        picked = [catalog[i]["id"] for i in idx]
        inserted = r["gold"] not in picked
        if inserted:
            picked[-1] = r["gold"]
        yield picked, inserted


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", type=Path, required=True, help="folder with train.csv and misconception_mapping.csv")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--candidates", type=int, default=21, help="shortlist size, split evenly across the three areas")
    ap.add_argument("--negatives", choices=("bm25", "random"), default="bm25",
                    help="bm25: hard negatives retrieved blind to the label; random: even split across areas")
    ap.add_argument("--one-per-question", action="store_true", help="one distractor per question (independent tasks)")
    ap.add_argument("--fold", type=int, choices=range(5),
                    help="only the questions of this fold (the split scripts/train.py uses), with the full catalogue; "
                         "pair it with the checkpoint trained with the same --fold")
    args = ap.parse_args(argv)
    if args.candidates < 3:
        ap.error("--candidates must be at least 3 (one per area)")
    held_out = None
    if args.fold is not None:
        pairs = load_pairs(args.data)
        held_out = set(pairs.question_id[assign_folds(pairs) == args.fold].astype(int))
    tasks, catalog = build(pd.read_csv(args.data / "train.csv"), pd.read_csv(args.data / "misconception_mapping.csv"),
                           args.candidates, negatives=args.negatives, one_per_question=args.one_per_question,
                           held_out=held_out)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "tasks.jsonl").write_text("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in tasks),
                                          encoding="utf-8")
    (args.out / "catalog.json").write_text(json.dumps({"items": catalog}, ensure_ascii=False), encoding="utf-8")
    areas = Counter(t["topic"] for t in tasks)
    covered = sum(not t["gold_inserted"] for t in tasks)
    print(f"{len(tasks)} tasks, {len(catalog)} misconceptions in the catalogue; tasks by area: {dict(areas)}; "
          f"gold among the {args.negatives} shortlist (coverage@{args.candidates}): {covered}/{len(tasks)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
