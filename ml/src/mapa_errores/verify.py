"""Deterministic checks on multiple-choice items: key consistency, duplicate options and,
for options written as a single LaTeX expression, distractors mathematically equal to the key.

Usage:
  uv run python -m mapa_errores.verify ../data/es/private/items.json [--checks checks.json] [--seed-eval]

The output names items and option letters only, never their text, so a run does not expose
the test split to whoever reads the log.
"""

import argparse
import json
import re
import sys
from itertools import combinations
from pathlib import Path

from lark.exceptions import LarkError
from sympy import Expr, Symbol, pi, simplify, sympify
from sympy.parsing.latex import parse_latex

ERROR, WARNING = "error", "warning"
SEVERITY = {
    "KEY_MISMATCH": ERROR,  # the key table and the worked solution disagree
    "DUPLICATE_OPTIONS": ERROR,  # two options with the same text
    "DISTRACTOR_EQUALS_KEY": ERROR,  # a distractor is mathematically the key: two right answers
    "EXPECTED_MISMATCH": ERROR,  # the key does not equal the value in the checks file
    "EXPECTED_MATCHES_DISTRACTOR": ERROR,  # a distractor equals the value in the checks file
    "KEY_NOT_IN_SOLUTION": WARNING,  # the solution has no **Clave: X**
    "DISTRACTORS_EQUIVALENT": WARNING,  # two distractors say the same thing: one is wasted
}
UNIT = re.compile(r"\\?\s*\\mathrm\{[^}]*\}(\^\{?\d\}?)?")


def to_expr(option: str) -> Expr | None:
    """The option as a SymPy expression, or None when it is text, an equation or does not parse."""
    # a unit word may follow the math ("$10$ cm"); every option of an item uses the same one
    m = re.fullmatch(r"\$([^$]+)\$(\s*[a-záéíóúñ]+(\^?\d|²|³)?)?", option.strip())
    if not m:
        return None
    s = m.group(1)
    s = UNIT.sub("", s)
    s = re.sub(r"\\pi\b", " p_{i}", s)  # the lark grammar has no \pi; a placeholder symbol stands in
    s = s.replace("{,}", ".").replace(r"\dfrac", r"\frac").replace(r"\%", "")
    s = re.sub(r"\\left|\\right|\\[ ,;!]", "", s).strip()
    # exact decimals: 0.25 becomes 25/100, so comparisons never meet float rounding
    s = re.sub(r"(\d+)\.(\d+)", lambda m: rf"\frac{{{m[1]}{m[2]}}}{{1{'0' * len(m[2])}}}", s)
    try:
        expr = parse_latex(s, backend="lark")
    except (LarkError, ValueError, TypeError, NotImplementedError):  # text it cannot read
        return None
    return expr.subs(Symbol("p_{i}"), pi) if isinstance(expr, Expr) else None


def equal(a: Expr, b: Expr) -> bool:
    try:
        return simplify(a - b) == 0
    except TypeError:  # e.g. comparing an expression with a non-expression
        return False


def _norm(text: str) -> str:
    return re.sub(r"\s+", "", text)


def check_item(q: dict, expected: str | None = None) -> list[dict]:
    found = []

    def flag(code, *letters):
        found.append({"id": q["id"], "code": code, "severity": SEVERITY[code], "letters": "".join(letters)})

    key = q["answer"]
    if "solution_answer" in q:
        if q["solution_answer"] is None:
            flag("KEY_NOT_IN_SOLUTION")
        elif q["solution_answer"] != key:
            flag("KEY_MISMATCH", key, q["solution_answer"])

    opts = q["options"]
    exprs = {k: to_expr(v) for k, v in opts.items()}
    for a, b in combinations(sorted(opts), 2):
        if _norm(opts[a]) == _norm(opts[b]):
            flag("DUPLICATE_OPTIONS", a, b)
        elif exprs[a] is not None and exprs[b] is not None and equal(exprs[a], exprs[b]):
            flag("DISTRACTOR_EQUALS_KEY" if key in (a, b) else "DISTRACTORS_EQUIVALENT", a, b)

    if expected is not None:
        value = sympify(expected)
        if exprs[key] is None or not equal(exprs[key], value):
            flag("EXPECTED_MISMATCH", key)
        for k, e in exprs.items():
            if k != key and e is not None and equal(e, value):
                flag("EXPECTED_MATCHES_DISTRACTOR", k)
    return found


def verify(items: list[dict], checks: dict[str, str]) -> dict:
    findings = [f for q in items for f in check_item(q, checks.get(q["id"]))]
    n_options = sum(len(q["options"]) for q in items)
    n_math = sum(to_expr(o) is not None for q in items for o in q["options"].values())
    return {
        "items": len(items),
        "items_with_errors": len({f["id"] for f in findings if f["severity"] == ERROR}),
        "options_checked_as_math": f"{n_math}/{n_options}",
        "items_with_expected_value": sum(q["id"] in checks for q in items),
        "findings": findings,
    }


# --- seeded defects: how many known errors the checks catch (the kit's "measure before you trust it") ---

def _other(letter: str) -> str:
    return "ABCD"[("ABCD".index(letter) + 1) % 4]


def _mutations(q: dict, checks: dict[str, str]):
    key, wrong = q["answer"], _other(q["answer"])
    if q.get("solution_answer") == key:
        yield "key_swapped_in_table", {**q, "answer": wrong}, "KEY_MISMATCH"
    yield "distractor_copies_key", {**q, "options": {**q["options"], wrong: q["options"][key]}}, "DUPLICATE_OPTIONS"
    inner = re.fullmatch(r"\$([^$]+)\$", q["options"][key].strip())
    if inner and to_expr(q["options"][key]) is not None:
        rewritten = rf"$\frac{{2\left({inner.group(1)}\right)}}{{2}}$"
        yield "distractor_rewrites_key", {**q, "options": {**q["options"], wrong: rewritten}}, "DISTRACTOR_EQUALS_KEY"
    if q["id"] in checks:
        # the key is wrong in both the table and the solution: only the checks file can see it
        yield "key_wrong_everywhere", {**q, "answer": wrong, "solution_answer": wrong}, "EXPECTED_MISMATCH"


def seed_eval(items: list[dict], checks: dict[str, str]) -> dict:
    clean = {q["id"] for q in items if not check_item(q, checks.get(q["id"]))}
    stats: dict[str, dict] = {}
    for q in items:
        if q["id"] not in clean:  # a mutation of an already flagged item proves nothing
            continue
        for name, mutated, expected_code in _mutations(q, checks):
            s = stats.setdefault(name, {"applied": 0, "caught": 0})
            s["applied"] += 1
            s["caught"] += any(f["code"] == expected_code for f in check_item(mutated, checks.get(q["id"])))
    for s in stats.values():
        s["recall"] = round(s["caught"] / s["applied"], 3)
    return {"clean_items_used": len(clean), "by_defect": stats}


def load_items(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["questions"] if isinstance(data, dict) else data


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("items", type=Path, help="items.json from mapa_errores.guides, or a bank.json")
    ap.add_argument("--checks", type=Path, help='JSON {"G08-01": "sqrt(6**2 + 8**2)", ...}: expected key values in SymPy syntax')
    ap.add_argument("--seed-eval", action="store_true", help="also report how many seeded defects are caught")
    ap.add_argument("--json", type=Path, help="write the full report here")
    args = ap.parse_args(argv)

    items = load_items(args.items)
    checks = json.loads(args.checks.read_text(encoding="utf-8")) if args.checks else {}
    unknown = set(checks) - {q["id"] for q in items}
    if unknown:
        ap.error(f"checks file names items that do not exist: {sorted(unknown)}")
    report = verify(items, checks)
    if args.seed_eval:
        report["seed_eval"] = seed_eval(items, checks)

    for f in report["findings"]:
        print(f"{f['severity']:7} {f['id']} {f['code']} {f['letters']}")
    summary = {k: v for k, v in report.items() if k != "findings"}
    print(json.dumps(summary, indent=1))
    if args.json:
        args.json.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return 1 if report["items_with_errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
