# /// script
# requires-python = ">=3.10"
# dependencies = ["jsonschema>=4"]
# ///
"""Validate an artifact directory or a single bank file against the contracts.

Usage: uv run contracts/validate.py [ARTIFACT_DIR]   (default: contracts/fixtures)
       uv run contracts/validate.py --only bank PATH
Exits non-zero and prints every problem found.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

HERE = Path(__file__).parent
LETTERS = ("A", "B", "C", "D")


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def schema_errors(name: str, data: dict) -> list[str]:
    validator = Draft202012Validator(load(HERE / f"{name}.schema.json"))
    problems = []
    for error in validator.iter_errors(data):
        path = "/".join(map(str, error.path))
        value = error.validator_value
        detail = f'violates "{error.validator}"'
        if type(value) in (int, float) or value in ("array", "boolean", "integer", "null", "number", "object", "string"):
            detail += f" ({value})"
        problems.append(f"{name}.json: {path}: {detail}")
    return problems


def bank_errors(bank: dict, catalog_ids: set[str] | None = None) -> list[str]:
    """Check a bank that has passed schema validation."""
    problems: list[str] = []
    question_ids = [q["id"] for q in bank["questions"]]
    if len(set(question_ids)) != len(question_ids):
        problems.append("bank.json: duplicate question ids")
    for q in bank["questions"]:
        distractors = [letter for letter in LETTERS if letter != q["answer"]]
        if sorted(q["tags"]) != distractors:
            problems.append(f"bank.json: {q['id']}: tags must cover exactly the distractors {distractors}")
        for letter, tags in q["tags"].items():
            scores = [t["score"] for t in tags]
            if scores != sorted(scores, reverse=True):
                problems.append(f"bank.json: {q['id']}/{letter}: tags not sorted by score")
            if catalog_ids is not None:
                for t in tags:
                    if t["error"] not in catalog_ids:
                        problems.append(f"bank.json: {q['id']}/{letter}: unknown error {t['error']}")
    return problems


def validate(directory: Path) -> list[str]:
    problems: list[str] = []
    catalog, bank, manifest = (load(directory / f"{n}.json") for n in ("catalog", "bank", "manifest"))
    for name, data in (("catalog", catalog), ("bank", bank), ("manifest", manifest)):
        problems += schema_errors(name, data)
    if problems:
        return problems  # cross-checks below assume valid shapes

    ids = [item["id"] for item in catalog["items"]]
    catalog_ids = set(ids)
    if len(catalog_ids) != len(ids):
        problems.append("catalog.json: duplicate error ids")
    problems += bank_errors(bank, catalog_ids)

    n, dim = len(ids), manifest["dim"]
    if manifest["n_catalog"] != n:
        problems.append(f"manifest.json: n_catalog={manifest['n_catalog']} but catalogue has {n} items")
    digest = hashlib.sha256((directory / "catalog.json").read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if manifest["catalog_sha256"] != digest:
        problems.append(f"manifest.json: catalog_sha256 mismatch (expected {digest})")

    raw = (directory / "catalog.f32").read_bytes()
    if len(raw) != n * dim * 4:
        problems.append(f"catalog.f32: {len(raw)} bytes, expected {n * dim * 4}")
    else:
        for row in range(n):
            values = struct.unpack_from(f"<{dim}f", raw, row * dim * 4)
            norm = math.sqrt(sum(v * v for v in values))
            if abs(norm - 1.0) > 1e-3:
                problems.append(f"catalog.f32: row {row} has L2 norm {norm:.4f}, expected 1")
    return problems


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--only", choices=("bank",),
        help="validate a single bank file and skip the unknown error ID check, which requires the catalogue",
    )
    parser.add_argument(
        "path", nargs="?", type=Path, metavar="PATH",
        help="artifact directory (default: contracts/fixtures) or bank file with --only bank",
    )
    args = parser.parse_args()
    if args.only == "bank":
        if args.path is None:
            parser.error("--only bank requires a bank file path")
        target = args.path
        try:
            bank = load(target)
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            found = [f"bank.json: {error}"]
        else:
            found = schema_errors("bank", bank)
            if not found:
                found = bank_errors(bank)
    else:
        target = args.path or HERE / "fixtures"
        found = validate(target)
    for line in found:
        print(line)
    print(f"{target}: {'OK' if not found else f'{len(found)} problem(s)'}")
    sys.exit(1 if found else 0)
