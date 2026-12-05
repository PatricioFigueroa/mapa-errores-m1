import json

from mapa_errores.bench import HarnessError, build_tasks, main, run_task, spread

# Invented catalogue and items (never real ones).
CATALOG = [
    {"id": "E001", "topic": "potencias-raices", "name": "Multiplica base por exponente", "description": "2^3 = 6"},
    {"id": "E002", "topic": "algebra", "name": "Suma términos no semejantes", "description": "2x + 3 = 5x"},
    {"id": "E050", "topic": "funcion-cuadratica", "name": "Confunde vértice con corte", "description": "-"},
]
ITEM = {"id": "G04-01", "topic": "algebra", "stem": "¿2x+3?", "options": {"A": "2x+3", "B": "5x", "C": "6x", "D": "5"},
        "answer": "A"}
TASK = build_tasks([ITEM], {"G04-01": {"B": [{"error": "E002"}]}}, CATALOG)[0][0]


class Scripted:
    """A fake chat model that returns the given replies in order and reports fixed usage."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.seen = []

    def __call__(self, messages):
        self.seen.append(messages)
        return self.replies.pop(0), 10, 2


def test_build_tasks_uses_first_label_and_skips_unknown_or_empty():
    labels = {"G04-01": {"B": [{"error": "E002"}, {"error": "E001"}], "C": [], "D": [{"error": "E999"}]}}
    tasks, skipped = build_tasks([ITEM], labels, CATALOG)
    assert [(t["id"], t["gold"]) for t in tasks] == [("G04-01-B", "E002")]
    assert skipped == 2


def test_v0_one_call_correct():
    chat = Scripted('Claro: {"error": "E002"}')
    row = run_task(chat, "v0", TASK, CATALOG, 1, "fake")
    assert (row["grade"]["correct"], row["model_calls"], row["in_tokens"], row["status"]) == (1, 1, 10, "ok")
    assert "2x + 3 = 5x" in chat.seen[0][0]["content"]  # v0 sees every description


def test_v0_retries_once_then_gives_up():
    row = run_task(Scripted("no sé", '{"error": "E777"}'), "v0", TASK, CATALOG, 1, "fake")
    assert (row["grade"]["correct"], row["model_calls"], row["answer"]) == (0, 2, None)


def test_v1_router_then_specialist_sees_only_its_group():
    chat = Scripted('{"group": "numeros-algebra"}', '{"error": "E002"}')
    row = run_task(chat, "v1", TASK, CATALOG, 1, "fake")
    assert row["grade"]["correct"] == 1
    assert set(row["by_agent"]) == {"router", "specialist:numeros-algebra"}
    specialist_prompt = chat.seen[1][0]["content"]
    assert "E002" in specialist_prompt and "E050" not in specialist_prompt


def test_v1_wrong_route_cannot_answer_outside_its_group():
    chat = Scripted('{"group": "funciones-datos"}', '{"error": "E002"}', '{"error": "E050"}')
    row = run_task(chat, "v1", TASK, CATALOG, 1, "fake")
    assert row["grade"]["correct"] == 0 and row["model_calls"] == 3


def test_v2_loads_skill_then_answers():
    chat = Scripted('{"action": "load_skill", "skill": "numeros-algebra"}', '{"action": "answer", "error": "E002"}')
    row = run_task(chat, "v2", TASK, CATALOG, 1, "fake")
    assert (row["grade"]["correct"], row["model_calls"]) == (1, 2)
    assert [c["agent"] for c in row["trace"]] == ["loop", "loop"]
    assert row["trace"][1]["reply"] == '{"action": "answer", "error": "E002"}'
    assert "2x + 3 = 5x" not in chat.seen[0][0]["content"]  # descriptions only after loading
    assert "2x + 3 = 5x" in chat.seen[1][-1]["content"]


def test_v2_stops_after_max_turns():
    row = run_task(Scripted(*['{"action": "think"}'] * 4), "v2", TASK, CATALOG, 1, "fake")
    assert (row["grade"]["correct"], row["model_calls"]) == (0, 4)


def test_correct_any_accepts_a_second_label():
    task = build_tasks([ITEM], {"G04-01": {"B": [{"error": "E001"}, {"error": "E002"}]}}, CATALOG)[0][0]
    row = run_task(Scripted('{"error": "E002"}'), "v0", task, CATALOG, 1, "fake")
    assert row["grade"] == {"correct": 0, "correct_any": 1}


def test_nested_or_odd_json_does_not_crash():
    row = run_task(Scripted('{"error": [], "x": {"y": 1}}', 'ok: {"error": "E002", "why": {"a": "}"}}'), "v0",
                   TASK, CATALOG, 1, "fake")
    assert row["grade"]["correct"] == 1 and row["model_calls"] == 2


def test_backend_failure_is_a_harness_error_not_a_wrong_answer():
    def broken(messages):
        raise HarnessError("codex timed out")
    row = run_task(broken, "v0", TASK, CATALOG, 1, "fake")
    assert (row["status"], row["failed_calls"], row["model_calls"]) == ("error", 1, 0) and "grade" not in row


def test_build_tasks_skips_the_correct_option_and_unknown_letters():
    labels = {"G04-01": {"A": [{"error": "E002"}], "Z": [{"error": "E002"}], "B": [{"error": "E002"}]}}
    tasks, skipped = build_tasks([ITEM], labels, CATALOG)
    assert [t["id"] for t in tasks] == ["G04-01-B"] and skipped == 2


def test_hidden_context_drops_the_topic_line():
    chat = Scripted('{"error": "E002"}')
    run_task(chat, "v0", {**TASK, "context": ""}, CATALOG, 1, "fake")
    assert "Tema:" not in chat.seen[0][1]["content"]


def test_spread_takes_topics_in_turn():
    tasks = [{"id": i, "topic": t} for i, t in enumerate(["a", "a", "a", "b", "c"])]
    assert [t["id"] for t in spread(tasks, 4)] == [0, 3, 4, 1]


def test_tasks_cli(tmp_path):
    (tmp_path / "items.json").write_text(json.dumps([ITEM]), encoding="utf-8")
    (tmp_path / "labels.json").write_text(json.dumps({"labels": {"G04-01": {"B": [{"error": "E002"}]}}}), encoding="utf-8")
    (tmp_path / "catalog.json").write_text(json.dumps({"items": CATALOG}), encoding="utf-8")
    out = tmp_path / "tasks.jsonl"
    assert main(["tasks", "--items", str(tmp_path / "items.json"), "--labels", str(tmp_path / "labels.json"),
                 "--catalog", str(tmp_path / "catalog.json"), "--out", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8").splitlines()[0])["gold"] == "E002"
