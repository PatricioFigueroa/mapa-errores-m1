from pathlib import Path

import pandas as pd

from mapa_errores.bench import run_task
from mapa_errores.bench_eedi import area_of, build

FIXTURE = Path(__file__).parent / "fixtures" / "eedi"  # invented rows in the Eedi format


def test_area_rules():
    assert area_of("Linear Equations") == "algebra"
    assert area_of("Area of Simple Shapes") == "geometry-data"
    assert area_of("Block Graphs and Bar Charts") == "geometry-data"
    assert area_of("Time Series and Line Graphs") == "geometry-data"
    assert area_of("Place Value") == "number"


def test_shortlist_has_the_same_count_from_every_area():
    subjects = ["Place Value", "Linear Equations", "Area of Simple Shapes"]
    train = pd.DataFrame([
        {"QuestionId": q, "SubjectName": subjects[q % 3], "CorrectAnswer": "A", "QuestionText": "invented",
         **{f"Answer{k}Text": k for k in "ABCD"},
         "MisconceptionAId": None, "MisconceptionBId": 3 * q, "MisconceptionCId": 3 * q + 1, "MisconceptionDId": 3 * q + 2}
        for q in range(30)])
    mapping = pd.DataFrame({"MisconceptionId": range(90), "MisconceptionName": [f"m{i}" for i in range(90)]})
    tasks, catalog = build(train, mapping, n_candidates=9, negatives="random")
    group = {e["id"]: e["group"] for e in catalog}
    for t in tasks:
        counts = sorted(sum(group[c] == a for c in t["candidates"]) for a in set(group.values()))
        assert counts == [3, 3, 3] and t["gold"] in t["candidates"] and t["context"] == ""


def test_build_gives_each_task_its_gold_among_candidates():
    tasks, catalog = build(pd.read_csv(FIXTURE / "train.csv"), pd.read_csv(FIXTURE / "misconception_mapping.csv"),
                           n_candidates=3)
    assert [t["id"] for t in tasks] == ["Q1-A", "Q1-C", "Q2-B", "Q2-C", "Q3-A"]
    for t in tasks:
        assert t["gold"] in t["candidates"] and len(t["candidates"]) <= 3
    assert {e["id"]: e["group"] for e in catalog}["M2"] == "algebra"


def test_bm25_shortlist_is_lexical_and_marks_inserted_gold():
    train = pd.DataFrame([
        {"QuestionId": 1, "SubjectName": "Fractions", "CorrectAnswer": "A", "QuestionText": "add fractions halves thirds",
         "AnswerAText": "5/6", "AnswerBText": "2/5 adds numerators", "AnswerCText": "x", "AnswerDText": "y",
         "MisconceptionAId": None, "MisconceptionBId": 0, "MisconceptionCId": 1, "MisconceptionDId": None},
        {"QuestionId": 2, "SubjectName": "Angles", "CorrectAnswer": "A", "QuestionText": "angles on a straight line",
         "AnswerAText": "a", "AnswerBText": "b", "AnswerCText": "c", "AnswerDText": "d",
         "MisconceptionAId": None, "MisconceptionBId": 2, "MisconceptionCId": 3, "MisconceptionDId": None},
    ])
    mapping = pd.DataFrame({"MisconceptionId": range(4), "MisconceptionName": [
        "Adds numerators and denominators of fractions", "Thinks x is a fraction", "Angles on a straight line add to 90",
        "Confuses vertex"]})
    tasks, _ = build(train, mapping, n_candidates=2)
    first = next(t for t in tasks if t["id"] == "Q1-B")
    assert first["candidates"][0] == "M0" and not first["gold_inserted"]
    assert all(t["gold"] in t["candidates"] for t in tasks)
    assert len(build(train, mapping, n_candidates=2, one_per_question=True)[0]) == 2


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


def test_held_out_fold_keeps_full_catalogue_and_hides_its_labels():
    train = pd.read_csv(FIXTURE / "train.csv")
    mapping = pd.read_csv(FIXTURE / "misconception_mapping.csv")
    tasks, catalog = build(train, mapping, n_candidates=3, held_out={2})
    assert {t["id"].split("-")[0] for t in tasks} == {"Q2"}
    assert len(catalog) == len(mapping)  # unlabelled misconceptions stay as candidates
    assert all(e["group"] for e in catalog)  # M2 and M3 are labelled only by question 2: area from neighbours
