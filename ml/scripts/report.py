"""Aggregate result JSON files in docs/results into a Markdown table."""

import argparse
import json
import statistics
import sys
from pathlib import Path

METRICS = ("map25", "recall25", "top1", "mrr", "map25_seen", "map25_unseen")
LABELS = {"frequency": "Frequency prior", "bm25": "BM25", "e5_base": "e5-small, zero-shot", "finetuned": "e5-small, fine-tuned"}


def collect(results_dir: Path) -> dict[str, list[dict]]:
    """Group every run by method; baselines files hold several methods, fine-tuned files one run each."""
    runs: dict[str, list[dict]] = {}
    for path in sorted(results_dir.glob("baselines-fold*.json")):
        fold = int(path.stem.removeprefix("baselines-fold"))
        for method, result in json.loads(path.read_text(encoding="utf-8")).items():
            runs.setdefault(method, []).append({**result, "fold": fold})
    for path in sorted(results_dir.glob("finetuned-fold*-seed*.json")):
        runs.setdefault("finetuned", []).append(json.loads(path.read_text(encoding="utf-8")))
    return runs


def cell(values: list[float]) -> str:
    if len(values) == 1:
        return f"{values[0]:.3f}"
    return f"{statistics.mean(values):.3f} ± {statistics.stdev(values):.3f}"


def render(runs: dict[str, list[dict]]) -> str:
    lines = [
        "| Method | Runs | " + " | ".join(METRICS) + " |",
        "|---|---|" + "---|" * len(METRICS),
    ]
    for method in [m for m in LABELS if m in runs] + sorted(set(runs) - set(LABELS)):
        rows = runs[method]
        cells = [cell([r[m] for r in rows if r.get(m) is not None]) if any(r.get(m) is not None for r in rows) else "—" for m in METRICS]
        lines.append(f"| {LABELS.get(method, method)} | {len(rows)} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=Path("../docs/results"))
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    print(render(collect(args.results)))


if __name__ == "__main__":
    main()
