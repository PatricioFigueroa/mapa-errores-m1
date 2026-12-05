from pathlib import Path

import pandas as pd

from mapa_errores.bench import run_task
from mapa_errores.bench_eedi import area_of, build

FIXTURE = Path(__file__).parent / "fixtures" / "eedi"  # invented rows in the Eedi format


def test_area_rules():
    assert area_of("Linear Equations") == "algebra"
    assert area_of("Area of Simple Shapes") == "geometry-data"
    assert area_of("Place Value") == "number"


def test_build_gives_each_task_its_gold_among_candidates():
    tasks, catalog = build(pd.read_csv(FIXTURE / "train.csv"), pd.read_csv(FIXTURE / "misconception_mapping.csv"),
                           n_candidates=3)
    assert [t["id"] for t in tasks] == ["Q1-A", "Q1-C", "Q2-B", "Q2-C", "Q3-A"]
    for t in tasks:
        assert t["gold"] in t["candidates"] and len(t["candidates"]) <= 3
    assert {e["id"]: e["group"] for e in catalog}["M2"] == "algebra"


class Scripted:
    def __init__(self, *replies):
        self.replies = list(replies)

    def __call__(self, messages):
        return self.replies.pop(0), 1, 1


def test_run_task_restricts_the_catalogue_to_the_candidates():
    tasks, catalog = build(pd.read_csv(FIXTURE / "train.csv"), pd.read_csv(FIXTURE / "misconception_mapping.csv"),
                           n_candidates=2)
    task = next(t for t in tasks if t["id"] == "Q2-B")
    outsider = next(e["id"] for e in catalog if e["id"] not in task["candidates"])
    row = run_task(Scripted(f'{{"error": "{outsider}"}}', f'{{"error": "{task["gold"]}"}}'), "v0", task, catalog, 1, "f")
    assert row["grade"]["correct"] == 1 and row["model_calls"] == 2  # the outsider was refused, then a retry
