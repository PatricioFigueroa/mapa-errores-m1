import json

import pytest

from mapa_errores.bench import main, run_task
from mapa_errores.bench_retrieval import catalog_digest, paired_counts, shortlist_tasks

CATALOG = [{"id": f"E{i}", "name": name, "topic": "algebra"}
           for i, name in enumerate(("apple", "banana", "cherry"))]
TASK = {"id": "F-B", "stem": "banana", "topic": "algebra", "options": {"A": "a", "B": "banana"},
        "answer": "A", "chosen": "B", "gold": "E2", "golds": ["E2"]}


def test_shortlist_cli_replaces_pilot_list_without_using_gold(tmp_path):
    path, catalog, out = (tmp_path / name for name in ("tasks", "catalog", "out"))
    tasks = [{**TASK, "candidates": ["E2"], "gold_inserted": True}, {**TASK, "id": "G-B", "gold": "E1", "golds": ["E1"]}]
    path.write_text("".join(json.dumps(t) + "\n" for t in tasks))
    catalog.write_text(json.dumps({"items": CATALOG}))
    assert main(["shortlist", "--tasks", str(path), "--catalog", str(catalog), "--out", str(out), "--k", "1"]) == 0
    prepared = [json.loads(line) for line in out.read_text().splitlines()]
    assert [t["candidates"] for t in prepared] == [["E1"], ["E1"]]
    assert all(t["retriever"] == "bm25" and "gold_inserted" not in t for t in prepared)


def test_paired_counts_keep_misses_and_handle_ambiguity_and_outages():
    def row(candidates, golds, answer):
        task = {**TASK, "gold": golds[0], "golds": golds, "retriever": "e5", "candidates": candidates}
        return run_task(lambda _: (json.dumps({"error": answer}), 0, 0), "v0", task, CATALOG, 1, "fake")

    fixed = row(["E0", "E1"], ["E2", "E1"], "E1")
    broken = row(["E0", "E1"], ["E0"], "E1")
    missed = row(["E0"], ["E2"], "E0")
    assert fixed["grade"]["correct"] == 0 and fixed["grade"]["correct_any"] == 1
    assert paired_counts([fixed, broken, missed, {"status": "error"}]) == {
        "attempts": 4, "backend_errors": 1, "completed": 3, "recovered": 2,
        "baseline_hits": 1, "selector_hits": 1, "fixed": 1, "broken": 1}


def test_e5_query_and_catalogue_match_training_format():
    class RecordingRetriever:
        def fit(self, names):
            assert names == ["apple", "banana", "cherry"]

        def rank(self, queries, k):
            assert queries == ["query: Wrong answer: banana\nCorrect answer: a\nQuestion: banana"]
            assert k == 3
            return [[2, 1, 0]], None

    prepared = shortlist_tasks([TASK], CATALOG, RecordingRetriever(), "checkpoint", k=50)
    assert prepared[0]["candidates"] == ["E2", "E1", "E0"]


def test_run_cli_prints_paired_summary_and_keeps_results(tmp_path, capsys, monkeypatch):
    tasks, catalog = tmp_path / "tasks", tmp_path / "catalog"
    tasks.write_text(json.dumps({**TASK, "retriever": "bm25", "candidates": ["E0", "E2"],
                                 "catalog_sha": catalog_digest(CATALOG)}))
    catalog.write_text(json.dumps({"items": CATALOG}))
    monkeypatch.setattr("mapa_errores.bench.OpenAIChat", lambda *_: lambda _: ('{"error":"E2"}', 1, 1))
    assert main(["run", "--tasks", str(tasks), "--catalog", str(catalog), "--flow", str(tmp_path),
                 "--variant", "v0", "--model", "test", "--reps", "2"]) == 0
    results = [json.loads(line) for line in (tmp_path / "v0" / "results.jsonl").read_text().splitlines()]
    assert len(results) == 2 and all(row["retrieval"]["top1"] == "E0" for row in results)
    totals = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert totals["completed"] == totals["fixed"] == 2
    assert totals["broken"] == 0


def test_run_refuses_a_catalogue_edited_after_the_shortlist(tmp_path):
    tasks, catalog = tmp_path / "tasks", tmp_path / "catalog"
    tasks.write_text(json.dumps({**TASK, "retriever": "bm25", "candidates": ["E0", "E2"],
                                 "catalog_sha": catalog_digest(CATALOG)}))
    catalog.write_text(json.dumps({"items": [{**CATALOG[0], "name": "edited"}, *CATALOG[1:]]}))
    with pytest.raises(SystemExit):
        main(["run", "--tasks", str(tasks), "--catalog", str(catalog), "--flow", str(tmp_path),
              "--variant", "v0", "--model", "test"])


def test_selector_sees_candidates_in_retriever_order():
    seen = []

    def chat(messages):
        seen.append(messages[0]["content"])
        return '{"error": "E2"}', 1, 1

    run_task(chat, "v0", {**TASK, "retriever": "bm25", "candidates": ["E2", "E0"]}, CATALOG, 1, "fake")
    assert seen[0].index("E2:") < seen[0].index("E0:")


def test_shuffle_hides_the_retriever_order_but_keeps_the_baseline():
    seen = []

    def chat(messages):
        seen.append([line.split(":")[0].strip("- ") for line in messages[0]["content"].splitlines()
                     if line.startswith("- E")])
        return '{"error": "E2"}', 1, 1

    task = {**TASK, "retriever": "bm25", "candidates": ["E0", "E1", "E2"]}
    orders = set()
    for rep in range(6):
        row = run_task(chat, "v0", task, CATALOG, rep, "fake", shuffle=True)
        assert row["retrieval"]["top1"] == "E0"
        orders.add(tuple(seen[-1]))
    assert len(orders) > 1
