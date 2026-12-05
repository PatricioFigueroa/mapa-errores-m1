"""Convert the author's guide markdown files (guiaN.md) into a question bank and a fixed split.

Usage: uv run python -m mapa_errores.guides --guides-dir <dir with guiaN.md> --out ../data/es/private
"""

import argparse
import json
import re
import sys
from pathlib import Path

LETTERS = "ABCD"
TOPICS = {
    1: "potencias-raices",
    2: "algebra",
    3: "proporcionalidad",
    4: "ecuaciones-inecuaciones",
    5: "sistemas",
    6: "funcion-lineal-afin",
    7: "funcion-cuadratica",
    8: "geometria",
    9: "probabilidad",
    10: "repaso-integral",  # the "Ensayo" (review of guides 1 to 7) is guide 10 (decision D7)
}
DEV_QUESTIONS = {1, 6, 11}  # plus all of guide 1 (hoja-de-ruta, fase 5, paso 4)

TITLE = re.compile(r"^\*\*(GUÍA|ENSAYO) N\.º (\d+): (.+?)\*\*\s*$")
QUESTION = re.compile(r"^\*\*(\d+)\.\*\*\s*(.*)$")
OPTION = re.compile(r"^\*\*([A-D])\)\*\*\s*(.*)$")
TABLE_ROW = re.compile(r"^\|\s*(\d+)\s*\|([^|]*)\|([^|]*)\|([^|]*)\|\s*([A-D])\s*\|\s*$")
SOLUTION = re.compile(r"^\*\*Pregunta (\d+)\.\*\*\s*(.*)$")
SOLUTION_KEY = re.compile(r"\*\*Clave:\s*([A-D])\*\*")
FIGURE = re.compile(r"!\[|\\includegraphics|\bfiguras?\b", re.IGNORECASE)


class GuideError(ValueError):
    pass


def _clean(lines: list[str]) -> str:
    return re.sub(r"[ \t]+", " ", "\n".join(lines)).strip()


def guide_number(kind: str, number: int) -> int:
    return 10 if kind == "ENSAYO" else number


def parse_guide(text: str) -> list[dict]:
    """Return every question of one guide, figures included, with the key from both the table and the solution."""
    lines = [line for line in text.splitlines() if line.strip() not in (r"\newpage", "---")]
    title = next((TITLE.match(line) for line in lines if TITLE.match(line)), None)
    if title is None:
        raise GuideError("no title line like **GUÍA N.º N: ...**")
    guide = guide_number(title.group(1), int(title.group(2)))

    split_at = next((i for i, line in enumerate(lines) if "SECCIÓN 2" in line), len(lines))
    questions: dict[int, dict] = {}
    current, field = None, None
    for line in lines[:split_at]:
        if m := QUESTION.match(line):
            n = int(m.group(1))
            if n in questions:
                raise GuideError(f"G{guide:02d}-{n:02d}: duplicate question")
            current = questions[n] = {"stem": [m.group(2)], "options": {}}
            field = current["stem"]
        elif current is not None and (m := OPTION.match(line)):
            if m.group(1) in current["options"]:
                raise GuideError(f"guide {guide}, question {len(questions)}: option {m.group(1)} twice")
            field = current["options"].setdefault(m.group(1), [])
            field.append(m.group(2))
        elif field is not None:
            field.append(line)

    table, solutions = {}, {}
    sol_number = None
    for line in lines[split_at:]:
        if m := TABLE_ROW.match(line):
            n = int(m.group(1))
            if n in table:
                raise GuideError(f"G{guide:02d}-{n:02d}: duplicate key table row")
            table[n] = [c.strip() for c in m.groups()[1:]]
        elif m := SOLUTION.match(line):
            sol_number = int(m.group(1))
            if sol_number in solutions:
                raise GuideError(f"G{guide:02d}-{sol_number:02d}: duplicate solution header")
            solutions[sol_number] = [m.group(2)]
        elif sol_number is not None and line.startswith("**Tabla"):
            sol_number = None
        elif sol_number is not None:
            solutions[sol_number].append(line)

    out = []
    for n, q in sorted(questions.items()):
        qid = f"G{guide:02d}-{n:02d}"
        if sorted(q["options"]) != list(LETTERS):
            raise GuideError(f"{qid}: expected options A to D, found {sorted(q['options'])}")
        if n not in table:
            raise GuideError(f"{qid}: no row in the key table")
        skill, content, difficulty, answer = table[n]
        stem = _clean(q["stem"])
        options = {k: _clean(v) for k, v in q["options"].items()}
        solution = _clean(solutions.get(n, []))
        key = SOLUTION_KEY.search(solution)
        out.append({
            "id": qid,
            "guide": guide,
            "number": n,
            "topic": TOPICS[guide],
            "skill": skill,
            "content": content,
            "difficulty": difficulty,
            "stem": stem,
            "options": options,
            "answer": answer,
            "solution_answer": key.group(1) if key else None,
            "solution": solution,
            "has_figure": bool(FIGURE.search(stem) or any(FIGURE.search(o) for o in options.values())),
        })
    return out


def parse_dir(guides_dir: Path) -> list[dict]:
    items = []
    for path in sorted(guides_dir.glob("guia*.md")):
        try:
            items += parse_guide(path.read_text(encoding="utf-8"))
        except GuideError as e:
            raise GuideError(f"{path.name}: {e}") from e
    if not items:
        raise GuideError("no questions found in guia*.md files")
    ids = [q["id"] for q in items]
    if len(ids) != len(set(ids)):
        raise GuideError("two files produce the same guide number")
    return items


def split_of(item: dict) -> str:
    return "dev" if item["guide"] == 1 or item["number"] in DEV_QUESTIONS else "test"


def to_bank(items: list[dict]) -> dict:
    """bank.json per contracts/bank.schema.json; questions with figures are left out of version 1."""
    questions = []
    for q in items:
        if q["has_figure"]:
            continue
        questions.append({
            "id": q["id"], "topic": q["topic"], "skill": q["skill"], "difficulty": q["difficulty"],
            "stem": q["stem"], "options": q["options"], "answer": q["answer"], "solution": q["solution"],
            "tags": {k: [] for k in LETTERS if k != q["answer"]},
        })
    return {"version": 1, "questions": questions}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--guides-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True, help="folder for bank.json and items.json (kept out of git)")
    ap.add_argument("--split-out", type=Path, help="split.json, ids only; default: next to the --out folder")
    args = ap.parse_args(argv)
    split_out = args.split_out or args.out.parent / "split.json"
    try:
        items = parse_dir(args.guides_dir)
    except GuideError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    args.out.mkdir(parents=True, exist_ok=True)
    bank = to_bank(items)
    in_bank = {q["id"] for q in bank["questions"]}
    split = {s: [q["id"] for q in items if q["id"] in in_bank and split_of(q) == s] for s in ("dev", "test")}
    (args.out / "bank.json").write_text(json.dumps(bank, ensure_ascii=False, indent=1), encoding="utf-8")
    (args.out / "items.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    split_out.write_text(json.dumps(split, indent=1) + "\n", encoding="utf-8")
    excluded = [q["id"] for q in items if q["has_figure"]]
    print(f"{len(items)} questions read, {len(in_bank)} in the bank "
          f"({len(split['dev'])} dev, {len(split['test'])} test), {len(excluded)} left out for a figure:")
    print(" ".join(excluded))
    return 0


if __name__ == "__main__":
    sys.exit(main())
