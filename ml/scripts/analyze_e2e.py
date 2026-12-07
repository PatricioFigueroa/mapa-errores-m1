"""Pre-registered analysis of an end-to-end run (docs/results/preregistro-eedi-e2e.md).

    uv run python scripts/analyze_e2e.py --tasks ../data/eedi/bench-fold0/ft-k25.jsonl \
        --flows ../data/eedi/bench-fold0/e2e-s0 ../data/eedi/bench-fold0/e2e-s1 ../data/eedi/bench-fold0/e2e-s2 \
        --data ../data/eedi --fold 0

Prints aggregates only: accuracy, fixed/broken, and question-level paired tests against the
retriever's top-1 (sign-flip permutation and bootstrap, repetitions averaged per question).
"""

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path


def paired(a: dict, b: dict, ids, draws: int = 20000, seed: int = 0) -> dict:
    d = [b[i] - a[i] for i in sorted(ids)]
    obs = sum(d) / len(d)
    rng = random.Random(seed)
    hits = sum(abs(sum(x if rng.random() < .5 else -x for x in d)) / len(d) >= abs(obs) - 1e-12 for _ in range(draws))
    boot = sorted(sum(rng.choice(d) for _ in d) / len(d) for _ in range(5000))
    return {"diff": round(obs, 4), "ci95": [round(boot[124], 4), round(boot[4874], 4)],
            "p": round(max(hits, 1) / draws, 5), "n": len(d)}  # p is a Monte Carlo upper bound when no draw hits


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tasks", type=Path, required=True, help="the shortlist file the run used")
    ap.add_argument("--flows", type=Path, nargs="+", required=True, help="flow folders (shards) to merge")
    ap.add_argument("--data", type=Path, help="Eedi folder, to split tasks by labels seen in training")
    ap.add_argument("--fold", type=int, default=0)
    args = ap.parse_args()

    tasks = {t["id"]: t for t in map(json.loads, args.tasks.read_text(encoding="utf-8").splitlines())}
    golds = {i: set(t.get("golds", [t["gold"]])) for i, t in tasks.items()}
    base = {i: float(t["candidates"][0] in golds[i]) for i, t in tasks.items()}
    recovered = {i: bool(golds[i] & set(t["candidates"])) for i, t in tasks.items()}
    out = {"tasks": len(tasks), "retriever_top1": round(sum(base.values()) / len(tasks), 4),
           f"recall@{len(next(iter(tasks.values()))['candidates'])}": round(sum(recovered.values()) / len(tasks), 4)}
    unseen = set()
    if args.data:
        from mapa_errores.data import load_pairs
        from mapa_errores.split import assign_folds

        pairs = load_pairs(args.data)
        seen = {f"M{e}" for e in pairs.error_id[assign_folds(pairs) != args.fold]}
        unseen = {i for i in tasks if not golds[i] & seen}

    rows = defaultdict(list)
    for flow in args.flows:
        for f in sorted(flow.glob("*/results.jsonl")):
            rows[f.parent.name] += [json.loads(x) for x in f.read_text(encoding="utf-8").splitlines()]
    acc = {}
    for v, rs in sorted(rows.items()):
        ok = [r for r in rs if r["status"] == "ok"]
        per = defaultdict(list)
        for r in ok:
            per[r["prompt_id"]].append(r["grade"]["correct_any"])
        acc[v] = {i: sum(x) / len(x) for i, x in per.items()}
        out[v] = {
            "rows": len(rs), "errors": len(rs) - len(ok),
            "accuracy": round(sum(r["grade"]["correct_any"] for r in ok) / len(ok), 4),
            "accuracy_when_recovered": round(sum(r["grade"]["correct_any"] for r in ok if recovered[r["prompt_id"]])
                                             / max(1, sum(recovered[r["prompt_id"]] for r in ok)), 4),
            "fixed": sum(bool(r["grade"]["correct_any"]) and not r["retrieval"]["top1_hit"] for r in ok),
            "broken": sum(r["retrieval"]["top1_hit"] and not r["grade"]["correct_any"] for r in ok),
            "vs_retriever": paired(base, acc[v], acc[v].keys()),
            "calls_per_row": round(sum(r["model_calls"] for r in rs) / len(rs), 2),
            "latency_s": round(sum(r["latency_s"] for r in rs) / len(rs), 1),
        }
        if unseen:
            out[v]["vs_retriever_unseen_gold"] = paired(base, acc[v], unseen & acc[v].keys())
    for v, per_task in acc.items():
        if v != "v0" and "v0" in acc:
            out[f"{v}_vs_v0"] = paired(acc["v0"], per_task, acc["v0"].keys() & per_task.keys())
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
