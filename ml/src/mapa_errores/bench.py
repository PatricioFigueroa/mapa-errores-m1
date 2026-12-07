"""Benchmark: one structured call vs a router with specialists vs a single loop with skills,
on the same task: name the misconception behind a chosen distractor.

    uv run python -m mapa_errores.bench tasks --items ITEMS --labels LABELS --catalog CATALOG --out tasks.jsonl
    uv run python -m mapa_errores.bench run --tasks tasks.jsonl --catalog CATALOG --variant v2 --flow RUNS_DIR \
        --reps 2 --base-url http://localhost:11434/v1 --model qwen-local:q5_k_m

Traces hold the full prompts (items, catalogue): keep --flow inside a git-ignored folder, and
remember that a hosted backend (Groq, Codex) receives that text.

Every variant sees the same catalogue and the same knowledge; what changes is where the
knowledge sits. v0 puts every description in one prompt. v1 lets a router pick a group and
a specialist answer with that group's descriptions. v2 lists the groups as skills that one
loop loads on demand. Rows are written in the layout of the single-agent-loop-kit's
compare.py (results.jsonl per variant), so its report works on them directly.

The backend is any OpenAI-compatible chat endpoint (Ollama, Groq, ...). The API key, if any,
comes from the environment variable named by --api-key-env.
"""

import argparse
import json
import os
import random
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from mapa_errores.bench_retrieval import catalog_digest, paired_counts, shortlist_tasks

# Topic of an item -> knowledge group. Each group becomes a specialist (v1) or a skill (v2).
GROUPS = {
    "numeros-algebra": ["potencias-raices", "algebra", "proporcionalidad", "ecuaciones-inecuaciones", "sistemas"],
    "funciones-datos": ["funcion-lineal-afin", "funcion-cuadratica", "geometria", "probabilidad"],
}
TOPIC_GROUP = {topic: group for group, topics in GROUPS.items() for topic in topics}
MAX_LOOP_TURNS = 4

ROLE = ("Eres docente de matemática. Un estudiante eligió una alternativa incorrecta. "
        "Identifica el error conceptual del catálogo que mejor explica esa elección.")
ANSWER = 'Responde solo con JSON: {"error": "<id del catálogo>"}.'


# ---------- tasks ----------

def build_tasks(items: list[dict], labels: dict, catalog: list[dict]) -> tuple[list[dict], int]:
    """One task per labeled distractor; the first label is the gold answer. Returns tasks and how many were skipped."""
    known = {e["id"] for e in catalog}
    tasks, skipped = [], 0
    for q in items:
        for letter, tags in labels.get(q["id"], {}).items():
            # only real distractors with a known first label; the correct option or a missing letter is skipped
            if letter == q["answer"] or letter not in q["options"] or not tags or tags[0]["error"] not in known:
                skipped += 1
                continue
            tasks.append({
                "id": f"{q['id']}-{letter}", "topic": q["topic"], "stem": q["stem"], "options": q["options"],
                "answer": q["answer"], "chosen": letter, "gold": tags[0]["error"],
                "golds": [tag["error"] for tag in tags if tag["error"] in known],
            })
    return tasks, skipped


def group_of(entry: dict) -> str:
    return entry.get("group") or TOPIC_GROUP.get(entry["topic"], "funciones-datos")


def groups_in(catalog: list[dict]) -> list[str]:
    """Groups present in this catalogue, the Spanish ones first in their fixed order (stable prompts)."""
    present = {group_of(e) for e in catalog}
    return [g for g in GROUPS if g in present] + sorted(present - set(GROUPS))


def skill_text(group: str, catalog: list[dict]) -> str:
    rows = "\n".join(f"- {e['id']}: {e['name']}" + (f". {e['description']}" if e.get("description") else "")
                     for e in catalog if group_of(e) == group)
    return (f"Grupo {group}. Calcula qué resultado produciría cada error del grupo y compáralo con la alternativa "
            f"elegida; prefiere el error que la reproduce exactamente.\n{rows}")


def item_text(t: dict) -> str:
    opts = "\n".join(f"{k}) {v}" for k, v in t["options"].items())
    context = t.get("context", t["topic"])  # Eedi tasks hide their area (context ""), so it cannot hint the group
    head = f"Tema: {context}\n" if context else ""
    return f"{head}Pregunta: {t['stem']}\n{opts}\nCorrecta: {t['answer']}. Elegida por el estudiante: {t['chosen']}."


class HarnessError(Exception):
    """The backend failed (timeout, process or transport error): not a wrong answer."""


# ---------- model access ----------

@dataclass
class Usage:
    calls: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    by_agent: dict = field(default_factory=dict)
    trace: list = field(default_factory=list)
    failed: int = 0

    def call(self, chat, agent: str, messages: list[dict]) -> str:
        """Every model call goes through here, so counts and the trace cannot drift apart."""
        try:
            text, tin, tout = chat(messages)
        except Exception:
            self.failed += 1  # a failed attempt still cost time; the row reports it
            raise
        self.calls += 1
        self.tokens_in += tin
        self.tokens_out += tout
        a = self.by_agent.setdefault(agent, {"calls": 0, "input_tokens": 0})
        a["calls"] += 1
        a["input_tokens"] += tin
        self.trace.append({"agent": agent, "messages": messages, "reply": text, "in_tokens": tin, "out_tokens": tout})
        return text


class OpenAIChat:
    def __init__(self, base_url: str, model: str, api_key: str | None, timeout: float = 300):
        self.url, self.model, self.timeout = base_url.rstrip("/") + "/chat/completions", model, timeout
        self.headers = {"Content-Type": "application/json"} | ({"Authorization": f"Bearer {api_key}"} if api_key else {})

    def __call__(self, messages: list[dict]) -> tuple[str, int, int]:
        data = json.dumps({"model": self.model, "messages": messages, "temperature": 0}).encode()
        req = urllib.request.Request(self.url, data=data, headers=self.headers)
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            body = json.loads(r.read())
        usage = body.get("usage") or {}
        return body["choices"][0]["message"]["content"] or "", usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)


class CodexChat:
    """A ChatGPT-plan model through the Codex CLI (`codex exec`), one process per call.
    shortcut: Codex adds its own system prompt, so in_tokens include that overhead; compare
    tokens only between runs on the same backend. Use an API backend for token claims."""

    def __init__(self, model: str, effort: str = "low", workdir: Path | None = None):
        self.model, self.effort = model, effort
        self.workdir = workdir or Path(os.environ.get("TEMP", ".")) / "bench-codex"  # empty dir: no repo to read
        self.workdir.mkdir(parents=True, exist_ok=True)

    def __call__(self, messages: list[dict]) -> tuple[str, int, int]:
        transcript = "\n\n".join(f"[{m['role'].upper()}]\n{m['content']}" for m in messages)
        prompt = (f"{transcript}\n\n[INSTRUCCIÓN]\nEscribe solo el siguiente mensaje del asistente en esta conversación. "
                  "No ejecutes comandos ni leas archivos.")
        cmd = ["codex", "exec", "-m", self.model, "-c", f"model_reasoning_effort={self.effort}", "-s", "read-only",
               "--skip-git-repo-check", "--json", "-"]
        try:
            p = subprocess.run(cmd, check=False, input=prompt, capture_output=True, text=True, encoding="utf-8",
                               cwd=self.workdir, timeout=600, shell=sys.platform == "win32")  # codex is a .cmd shim
        except subprocess.TimeoutExpired as e:
            raise HarnessError("codex timed out") from e
        text, tin, tout = "", 0, 0
        for line in p.stdout.splitlines():
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            if e.get("type") == "item.completed" and e.get("item", {}).get("type") == "agent_message":
                text = e["item"]["text"]
            elif e.get("type") == "turn.completed":
                u = e.get("usage") or {}
                tin, tout = u.get("input_tokens", 0), u.get("output_tokens", 0)
        if p.returncode != 0 or not text:  # a partial or empty turn is a backend failure, not an answer
            raise HarnessError(f"codex exited {p.returncode}{' without a reply' if not text else ''}")
        return text, tin, tout


def parse_json(text: str) -> dict:
    """First JSON object in the reply, nested values included; small models wrap it in prose or fences."""
    decoder = json.JSONDecoder()
    for m in re.finditer(r"\{", text):
        try:
            value, _ = decoder.raw_decode(text, m.start())
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    return {}


def _str(value) -> str | None:
    return value if isinstance(value, str) else None  # {"error": []} must not crash a set lookup


def ask(chat, usage: Usage, agent: str, messages: list[dict], key: str, valid: set[str]) -> str | None:
    """One call, plus one retry when the answer is not a valid value: the same verifier for every variant."""
    for _ in range(2):
        text = usage.call(chat, agent, messages)
        value = _str(parse_json(text).get(key))
        if value in valid:
            return value
        messages = messages + [{"role": "assistant", "content": text},
                               {"role": "user", "content": f'"{key}" debe ser uno de: {", ".join(sorted(valid))}. {ANSWER if key == "error" else ""}'}]
    return None


# ---------- variants ----------

def v0_single(chat, t: dict, catalog: list[dict], usage: Usage) -> str | None:
    knowledge = "\n\n".join(skill_text(g, catalog) for g in groups_in(catalog))
    msgs = [{"role": "system", "content": f"{ROLE}\n\nCatálogo:\n{knowledge}\n\n{ANSWER}"},
            {"role": "user", "content": item_text(t)}]
    return ask(chat, usage, "single", msgs, "error", {e["id"] for e in catalog})


def v1_router(chat, t: dict, catalog: list[dict], usage: Usage) -> str | None:
    groups = groups_in(catalog)
    router = [{"role": "system", "content": "Clasifica la pregunta en un grupo de conocimiento: "
                                             f"{', '.join(groups)}. Responde solo con JSON: {{\"group\": \"<grupo>\"}}."},
              {"role": "user", "content": item_text(t)}]
    group = ask(chat, usage, "router", router, "group", set(groups)) or groups[0]
    ids = {e["id"] for e in catalog if group_of(e) == group}
    msgs = [{"role": "system", "content": f"{ROLE}\n\n{skill_text(group, catalog)}\n\n{ANSWER}"},
            {"role": "user", "content": item_text(t)}]
    return ask(chat, usage, f"specialist:{group}", msgs, "error", ids)


def v2_loop(chat, t: dict, catalog: list[dict], usage: Usage) -> str | None:
    names = "\n".join(f"- {e['id']}: {e['name']}" for e in catalog)
    groups = groups_in(catalog)
    skills = "\n".join(f"- {g}: descripciones y método para los temas {', '.join(GROUPS[g])}" if g in GROUPS
                       else f"- {g}: método y errores del área {g}" for g in groups)
    msgs = [{"role": "system", "content": (
        f"{ROLE}\n\nCatálogo (solo nombres):\n{names}\n\nHabilidades que puedes cargar:\n{skills}\n\n"
        'En cada turno responde solo con JSON: {"action": "load_skill", "skill": "<habilidad>"} para leer una '
        'habilidad, o {"action": "answer", "error": "<id>"} para responder.')},
        {"role": "user", "content": item_text(t)}]
    ids = {e["id"] for e in catalog}
    for _ in range(MAX_LOOP_TURNS):
        text = usage.call(chat, "loop", msgs)
        reply = parse_json(text)
        msgs = msgs + [{"role": "assistant", "content": text}]
        if reply.get("action") == "answer" and _str(reply.get("error")) in ids:
            return reply["error"]
        if reply.get("action") == "load_skill" and _str(reply.get("skill")) in groups:
            msgs.append({"role": "user", "content": skill_text(reply["skill"], catalog)})
        else:
            msgs.append({"role": "user", "content": "Respuesta no válida. Usa load_skill con una habilidad listada "
                                                    "o answer con un id del catálogo."})
    return None


VARIANTS = {"v0": v0_single, "v1": v1_router, "v2": v2_loop}


def run_task(chat, variant: str, t: dict, catalog: list[dict], rep: int, model: str, shuffle: bool = False) -> dict:
    usage, start = Usage(), time.perf_counter()
    row = {"prompt_id": t["id"], "rep": rep, "model": model, "tags": [t["topic"]]}
    if "retriever" in t:
        candidates = t["candidates"]
        golds = set(t.get("golds", [t["gold"]]))
        row["retrieval"] = {"name": t["retriever"], "k": len(candidates), "top1": candidates[0],
                            "top1_hit": candidates[0] in golds, "recovered": bool(golds.intersection(candidates))}
    if "candidates" in t:  # a shortlist per task (Eedi's catalogue is too large for one prompt)
        rank = {c: i for i, c in enumerate(t["candidates"])}  # the selector sees the retriever's order
        catalog = sorted((e for e in catalog if e["id"] in rank), key=lambda e: rank[e["id"]])
        if shuffle:  # ablation: hide the retriever order, same shuffle for every variant
            random.Random(f"{t['id']}-{rep}").shuffle(catalog)
    try:
        answer = VARIANTS[variant](chat, t, catalog, usage)
        # correct: the first label (compare.py's default metric); correct_any: any listed label, for ambiguous items
        row |= {"status": "ok", "answer": answer, "grade": {
            "correct": int(answer == t["gold"]), "correct_any": int(answer in t.get("golds", [t["gold"]]))}}
    except (HarnessError, urllib.error.URLError, TimeoutError, KeyError) as e:  # not a wrong answer; compare.py skips it
        row |= {"status": "error", "error": type(e).__name__}
    row |= {"latency_s": round(time.perf_counter() - start, 3), "in_tokens": usage.tokens_in,
            "out_tokens": usage.tokens_out, "model_calls": usage.calls, "failed_calls": usage.failed,
            "by_agent": usage.by_agent,
            "trace": usage.trace}
    return row


def spread(tasks: list[dict], n: int) -> list[dict]:
    """N tasks taken round-robin across topics, so a pilot exercises every group (and the router)."""
    by_topic: dict[str, list[dict]] = {}
    for t in tasks:
        by_topic.setdefault(t["topic"], []).append(t)
    queues, picked = list(by_topic.values()), []
    while len(picked) < n and any(queues):
        for q in queues:
            if q and len(picked) < n:
                picked.append(q.pop(0))
    return picked


# ---------- CLI ----------

def _read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tasks", help="build tasks.jsonl from items, labels and a catalogue")
    t.add_argument("--items", type=Path, required=True)
    t.add_argument("--labels", type=Path, required=True, help='{"labels": {"G01-02": {"B": [{"error": "E003"}]}}}')
    t.add_argument("--catalog", type=Path, required=True)
    t.add_argument("--out", type=Path, required=True)
    s = sub.add_parser("shortlist", help="rank the full catalogue with BM25 or an E5 checkpoint, without adding labels")
    s.add_argument("--tasks", type=Path, required=True)
    s.add_argument("--catalog", type=Path, required=True)
    s.add_argument("--out", type=Path, required=True)
    s.add_argument("--k", type=int, required=True)
    s.add_argument("--encoder", help="E5 model or checkpoint used by the retriever (default: BM25)")
    r = sub.add_parser("run", help="run one variant and write <flow>/<variant>/results.jsonl")
    r.add_argument("--tasks", type=Path, required=True)
    r.add_argument("--catalog", type=Path, required=True)
    r.add_argument("--variant", choices=sorted(VARIANTS), required=True)
    r.add_argument("--flow", type=Path, required=True)
    r.add_argument("--reps", type=int, default=2)
    r.add_argument("--shuffle", action="store_true", help="show the shortlist in a seeded random order")
    r.add_argument("--limit", type=int, help="a pilot of N tasks, taken in turn from each topic")
    r.add_argument("--backend", choices=("openai", "codex"), default="openai",
                   help="openai: any OpenAI-compatible endpoint (--base-url); codex: the Codex CLI with a ChatGPT plan")
    r.add_argument("--base-url", default="http://localhost:11434/v1")
    r.add_argument("--model", required=True)
    r.add_argument("--api-key-env", help="name of the environment variable that holds the key")
    args = ap.parse_args(argv)

    if args.cmd == "tasks":
        items = _read_json(args.items)
        labels = _read_json(args.labels)["labels"]
        catalog = _read_json(args.catalog)["items"]
        tasks, skipped = build_tasks(items, labels, catalog)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in tasks), encoding="utf-8")
        print(f"{len(tasks)} tasks written, {skipped} distractors without a usable label skipped")
        return 0

    tasks = [json.loads(line) for line in args.tasks.read_text(encoding="utf-8").splitlines() if line.strip()]
    catalog = _read_json(args.catalog)["items"]
    if args.cmd == "shortlist":
        from mapa_errores.retrieve import BM25Retriever, EmbeddingRetriever

        if args.k < 1 or not tasks or not catalog:
            ap.error("shortlist requires a positive --k, tasks and a nonempty catalogue")
        if args.out.resolve() == args.tasks.resolve() or args.out.resolve() == args.catalog.resolve():
            ap.error("--out must differ from the input paths")
        retriever = EmbeddingRetriever(args.encoder) if args.encoder else BM25Retriever()
        prepared = shortlist_tasks(tasks, catalog, retriever, args.encoder or "bm25", args.k)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in prepared), encoding="utf-8")
        recovered = top1_hits = 0
        for task in prepared:
            golds = set(task.get("golds", [task["gold"]]))
            top1_hits += task["candidates"][0] in golds
            recovered += bool(golds.intersection(task["candidates"]))
        print(json.dumps({"tasks": len(prepared), "top1_hits": top1_hits, "recovered": recovered}))
        return 0

    tasks = spread(tasks, args.limit) if args.limit else tasks
    digest = catalog_digest(catalog)
    for task in tasks:
        if "retriever" in task and task.get("catalog_sha") != digest:
            ap.error(f"{task['id']}: --catalog differs from the one the shortlist was ranked on")
    key = os.environ.get(args.api_key_env) if args.api_key_env else None
    if args.api_key_env and not key:
        ap.error(f"environment variable {args.api_key_env} is not set")
    chat = CodexChat(args.model) if args.backend == "codex" else OpenAIChat(args.base_url, args.model, key)
    out = args.flow / args.variant / "results.jsonl"
    traces = out.parent / "traces"
    traces.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as f:
        for rep in range(1, args.reps + 1):
            for task in tasks:
                row = run_task(chat, args.variant, task, catalog, rep, args.model, args.shuffle)
                trace = row.pop("trace")
                (traces / f"{task['id']}-rep{rep}.json").write_text(
                    json.dumps({"task": task["id"], "gold": task["gold"], "calls": trace}, ensure_ascii=False, indent=1),
                    encoding="utf-8")
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
                print(f"{args.variant} rep{rep} {task['id']} {row['status']} correct={row.get('grade', {}).get('correct')} "
                      f"calls={row['model_calls']}", flush=True)
    if tasks and all("retriever" in task for task in tasks):
        with out.open(encoding="utf-8") as results:
            print(json.dumps(paired_counts(json.loads(line) for line in results)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
