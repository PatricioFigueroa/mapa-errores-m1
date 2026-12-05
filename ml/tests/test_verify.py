from mapa_errores.verify import check_item, seed_eval, to_expr, verify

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
