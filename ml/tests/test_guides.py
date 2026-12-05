import json

import pytest

from mapa_errores.guides import (
    GuideError,
    main,
    parse_dir,
    parse_guide,
    split_of,
    to_bank,
)

# Invented questions in the same format as the author's guides (never copy real ones here).
GUIDE = r"""**GUÍA N.º 4: Tema inventado**

**SECCIÓN 1: GUÍA PARA EL ESTUDIANTE**

**1.** ¿Cuánto es $2+3$?

Elige una.

**A)** $5$

**B)** $6$

**C)** $1$

**D)** $23$

**2.** Observa la figura.

**A)** $1$
**B)** $2$
**C)** $3$
**D)** $4$

\newpage

**SECCIÓN 2: CLAVE DE RESPUESTAS Y REVISIÓN DOCENTE**

| 1 | Representar | Suma | Bajo | A |
| 2 | Modelar | Figura | Medio | C |

**Soluciones desarrolladas**

**Pregunta 1.** $2+3=5$. **Clave: A**.

**Pregunta 2.** Se cuenta. **Clave: B**.

**Tabla de verificación**
"""


def test_parses_stem_options_and_keys():
    q1, q2 = parse_guide(GUIDE)
    assert q1["id"] == "G04-01" and q1["topic"] == "ecuaciones-inecuaciones"
    assert q1["stem"] == "¿Cuánto es $2+3$?\n\nElige una."
    assert q1["options"] == {"A": "$5$", "B": "$6$", "C": "$1$", "D": "$23$"}
    assert (q1["answer"], q1["solution_answer"]) == ("A", "A")
    assert (q2["answer"], q2["solution_answer"]) == ("C", "B")  # the parser keeps both; the verifier flags it


def test_marks_figures_and_leaves_them_out_of_the_bank():
    items = parse_guide(GUIDE)
    assert [q["has_figure"] for q in items] == [False, True]
    bank = to_bank(items)
    assert [q["id"] for q in bank["questions"]] == ["G04-01"]
    assert bank["questions"][0]["tags"] == {"B": [], "C": [], "D": []}


def test_fails_without_four_options():
    with pytest.raises(GuideError, match="G04-01: expected options A to D"):
        parse_guide(GUIDE.replace("**D)** $23$", ""))


def test_fails_without_key_row():
    with pytest.raises(GuideError, match="G04-01: no row in the key table"):
        parse_guide(GUIDE.replace("| 1 | Representar | Suma | Bajo | A |", ""))


def test_ensayo_is_guide_10():
    assert parse_guide(GUIDE.replace("GUÍA N.º 4", "ENSAYO N.º 1"))[0]["id"] == "G10-01"


def test_split_rule():
    assert split_of({"guide": 1, "number": 9}) == "dev"
    assert [split_of({"guide": 5, "number": n}) for n in (1, 2, 6, 11, 15)] == ["dev", "test", "dev", "dev", "test"]


def test_main_writes_bank_and_disjoint_split(tmp_path):
    (tmp_path / "guia4.md").write_text(GUIDE, encoding="utf-8")
    assert main(["--guides-dir", str(tmp_path), "--out", str(tmp_path / "out")]) == 0
    split = json.loads((tmp_path / "split.json").read_text(encoding="utf-8"))
    assert split == {"dev": ["G04-01"], "test": []}


def test_empty_input_leaves_outputs_untouched(tmp_path, capsys):
    source = tmp_path / "source"
    source.mkdir()
    out = tmp_path / "out"
    out.mkdir()
    paths = [out / "items.json", out / "bank.json", tmp_path / "split.json"]
    for path in paths:
        path.write_text("existing output", encoding="utf-8")

    for title_only in (False, True):
        if title_only:
            (source / "guia4.md").write_text(GUIDE.splitlines()[0], encoding="utf-8")
        with pytest.raises(GuideError, match="no questions"):
            parse_dir(source)
        assert main(["--guides-dir", str(source), "--out", str(out)]) == 2
        assert "no questions" in capsys.readouterr().err
        assert all(path.read_text(encoding="utf-8") == "existing output" for path in paths)


def test_guide_duplicates_and_structural_lines():
    for line in (
        "**1.** ¿Cuánto es $2+3$?",
        "| 1 | Representar | Suma | Bajo | A |",
        "**Pregunta 1.** $2+3=5$. **Clave: A**.",
    ):
        with pytest.raises(GuideError, match="G04-01"):
            parse_guide(GUIDE.replace(line, f"{line}\n{line}"))

    for line in ("Elige una.", "**D)** $23$", "**Pregunta 1.** $2+3=5$. **Clave: A**."):
        decorated = GUIDE.replace(line, f"{line}\n---\n\\newpage")
        assert parse_guide(decorated) == parse_guide(GUIDE)
    assert not parse_guide(GUIDE.replace("Observa la figura.", "Configura el modelo."))[1]["has_figure"]
    for figure in ("figura", "figuras", "![invented](diagram.png)", r"\includegraphics{diagram}"):
        assert parse_guide(GUIDE.replace("Observa la figura.", figure))[1]["has_figure"]
