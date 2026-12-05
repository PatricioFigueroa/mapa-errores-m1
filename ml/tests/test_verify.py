import json
import runpy
from pathlib import Path

import pytest

from mapa_errores.verify import check_item, main, seed_eval, to_expr, verify

# Invented items (never copy real ones here).


def item(options, answer="A", solution_answer="A", qid="G04-01"):
    return {"id": qid, "options": dict(zip("ABCD", options)), "answer": answer, "solution_answer": solution_answer}


def codes(q, expected=None):
    return [(f["code"], f["letters"]) for f in check_item(q, expected)]


def test_clean_item_has_no_findings():
    assert codes(item(["$5$", "$6$", "$1$", "$23$"])) == []


def test_to_expr_reads_chilean_decimals_units_and_roots():
    assert to_expr(r"$0{,}5$") == to_expr(r"$\frac{1}{2}$")
    assert str(to_expr(r"$12\ \mathrm{cm}^{2}$")) == "12"
    assert to_expr(r"$3\sqrt[3]{2}$") is not None
    assert str(to_expr(r"$25\pi\ \mathrm{cm}^{2}$")) == "25*pi"
    assert str(to_expr("$10$ cm")) == "10"
    assert to_expr("$3$ y $4$") is None
    assert to_expr("En el Paso 1") is None
    assert to_expr("$x=3$") is None  # equations are left to the text checks


def test_key_mismatch_between_table_and_solution():
    assert codes(item(["$5$", "$6$", "$1$", "$23$"], solution_answer="B")) == [("KEY_MISMATCH", "AB")]


def test_missing_key_in_solution_is_a_warning():
    f = check_item(item(["$5$", "$6$", "$1$", "$23$"], solution_answer=None))
    assert [(x["code"], x["severity"]) for x in f] == [("KEY_NOT_IN_SOLUTION", "warning")]


def test_duplicate_text_ignores_spaces():
    assert codes(item(["$5$", "$ 5 $", "$1$", "$23$"])) == [("DUPLICATE_OPTIONS", "AB")]


def test_distractor_equal_to_key_in_another_form():
    assert codes(item([r"$\frac{1}{2}$", "$0{,}5$", "$2$", "$3$"])) == [("DISTRACTOR_EQUALS_KEY", "AB")]
    assert codes(item([r"$2\sqrt{2}$", r"$\sqrt{8}$", "$2$", "$3$"])) == [("DISTRACTOR_EQUALS_KEY", "AB")]


def test_equivalent_distractors_are_a_warning():
    assert codes(item(["$1$", "$2^{2}$", "$4$", "$3$"])) == [("DISTRACTORS_EQUIVALENT", "BC")]


def test_expected_value_catches_a_key_wrong_everywhere():
    q = item(["$5$", "$6$", "$1$", "$23$"], answer="B", solution_answer="B")
    assert codes(q, "2 + 3") == [("EXPECTED_MISMATCH", "B"), ("EXPECTED_MATCHES_DISTRACTOR", "A")]
    assert codes(item(["$5$", "$6$", "$1$", "$23$"]), "2 + 3") == []


def test_report_counts_math_coverage():
    r = verify([item(["$5$", "hola", "$1$", "$23$"])], {})
    assert r["options_checked_as_math"] == "3/4" and r["items_with_errors"] == 0


def test_seed_eval_catches_every_seeded_defect_on_clean_items():
    items = [item(["$5$", "$6$", "$1$", "$23$"]), item([r"$\frac{3}{4}$", "$1$", "$2$", "$7$"], qid="G04-02")]
    stats = seed_eval(items, {"G04-01": "5"})["by_defect"]
    assert {name: s["recall"] for name, s in stats.items()} == {
        "key_swapped_in_table": 1.0,
        "distractor_copies_key": 1.0,
        "distractor_rewrites_key": 1.0,
        "key_wrong_everywhere": 1.0,
    }
    assert stats["key_wrong_everywhere"]["applied"] == 1


def test_checks_values_are_validated_and_exact(tmp_path, capsys):
    q = item(["$0{,}3$", "$1$", "$2$", "$3$"])
    items = tmp_path / "items.json"
    items.write_text(json.dumps([q]), encoding="utf-8")
    checks = tmp_path / "checks.json"
    argv = [str(items), "--checks", str(checks)]
    for invalid in ("len([1, 2])", "sqrt()", 3):
        checks.write_text(json.dumps({q["id"]: invalid}), encoding="utf-8")
        with pytest.raises(SystemExit) as error:
            main(argv)
        assert error.value.code == 2
        diagnostic = capsys.readouterr().err
        assert f"invalid expected value for {q['id']}" in diagnostic
        if isinstance(invalid, str):
            assert invalid not in diagnostic
    checks.write_text(json.dumps({q["id"]: "0.1 + 0.2"}), encoding="utf-8")
    assert main(argv) == 0


def test_bank_solution_key_and_finding_letters():
    q = item(["$5$", "$6$", "$1$", "$23$"])
    del q["solution_answer"]
    assert codes({**q, "solution": "Work. **Clave: B**."}) == [("KEY_MISMATCH", "AB")]
    assert codes({**q, "solution": "Work. **Clave: E**."}) == [("KEY_NOT_IN_SOLUTION", "")]
    assert codes({**q, "solution_answer": "invented text"}) == [("KEY_NOT_IN_SOLUTION", "")]


def test_option_equivalence_respects_units():
    assert codes(item([r"$1\ \mathrm{cm}$", r"$1\ \mathrm{m}$", "$1$ cm", "$1$ mm"]), "1") == [
        ("DISTRACTOR_EQUALS_KEY", "AC"),
        ("EXPECTED_MATCHES_DISTRACTOR", "C"),
    ]
    assert codes(item([r"$5\%$", "$5$", r"$5\ \mathrm{cm}^{2}$", "$5$ cm³"])) == []
    assert to_expr(r"$p_{i}$") is None


def test_contract_schema_errors_omit_instance_values():
    schema_errors = runpy.run_path(str(Path(__file__).resolve().parents[2] / "contracts" / "validate.py"))[
        "schema_errors"
    ]
    data = {"version": 1, "questions": [{"stem": ["invented private text"]}]}
    errors = schema_errors("bank", data)
    assert 'bank.json: questions/0/stem: violates "type" (string)' in errors
    assert all("invented private text" not in error for error in errors)
