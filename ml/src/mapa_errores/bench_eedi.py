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


def build(train: pd.DataFrame, mapping: pd.DataFrame, n_candidates: int = 21, seed: int = 0) -> tuple[list, list]:
    rows = []
    for q in train.itertuples(index=False):
        options = {k: str(getattr(q, f"Answer{k}Text")) for k in "ABCD"}
        for k in "ABCD":
            mid = getattr(q, f"Misconception{k}Id")
            if k == q.CorrectAnswer or pd.isna(mid):
                continue
            rows.append({"id": f"Q{q.QuestionId}-{k}", "area": area_of(q.SubjectName), "stem": q.QuestionText,
                         "options": options, "answer": q.CorrectAnswer, "chosen": k, "gold": f"M{int(mid)}"})

    votes: dict[str, Counter] = {}
    for r in rows:
        votes.setdefault(r["gold"], Counter())[r["area"]] += 1
    names = {f"M{m.MisconceptionId}": m.MisconceptionName for m in mapping.itertuples(index=False)}
    catalog = [{"id": mid, "topic": c.most_common(1)[0][0], "group": c.most_common(1)[0][0], "name": names[mid]}
               for mid, c in sorted(votes.items(), key=lambda kv: int(kv[0][1:]))]
    by_area: dict[str, list[str]] = {}
    for e in catalog:
        by_area.setdefault(e["group"], []).append(e["id"])

    # The same number of candidates from every area, the gold one counted in its own, so the
    # make-up of the shortlist says nothing about where the answer is. The area is not shown in
    # the prompt (context ""); it only drives --limit's spread.
    tasks = []
    per_area = n_candidates // len(by_area)
    gold_area = {e["id"]: e["group"] for e in catalog}
    for r in rows:
        rng = random.Random(f"{seed}-{r['id']}")
        picked = [r["gold"]]
        for area, ids in sorted(by_area.items()):
            pool = [m for m in ids if m != r["gold"]]
            picked += rng.sample(pool, min(per_area - (area == gold_area[r["gold"]]), len(pool)))
        tasks.append({**{k: v for k, v in r.items() if k != "area"}, "topic": r["area"], "context": "",
                      "golds": [r["gold"]], "candidates": sorted(picked, key=lambda m: int(m[1:]))})
    return tasks, catalog


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", type=Path, required=True, help="folder with train.csv and misconception_mapping.csv")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--candidates", type=int, default=21, help="shortlist size, split evenly across the three areas")
    args = ap.parse_args(argv)
    if args.candidates < 3:
        ap.error("--candidates must be at least 3 (one per area)")
    tasks, catalog = build(pd.read_csv(args.data / "train.csv"), pd.read_csv(args.data / "misconception_mapping.csv"),
                           args.candidates)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "tasks.jsonl").write_text("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in tasks),
                                          encoding="utf-8")
    (args.out / "catalog.json").write_text(json.dumps({"items": catalog}, ensure_ascii=False), encoding="utf-8")
    areas = Counter(t["topic"] for t in tasks)
    print(f"{len(tasks)} tasks, {len(catalog)} misconceptions in the catalogue; tasks by area: {dict(areas)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
