"""Expose the Spanish bank verifier over MCP stdio."""

import ast
import json
from pathlib import Path

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from mapa_errores import verify

REPO_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = REPO_ROOT / "data" / "es"
SKILL_PATH = REPO_ROOT / ".claude" / "skills" / "verify-items" / "SKILL.md"

mcp = MCPServer("mapa-errores-verifier")


def _data_path(value: str, argument: str) -> Path:
    try:
        path = Path(value).resolve()
    except (OSError, RuntimeError, ValueError):
        raise ToolError(f"{argument}: no se pudo resolver la ruta dentro de data/es/.") from None
    if not path.is_relative_to(DATA_DIR):
        raise ToolError(f"{argument}: la ruta debe estar dentro de data/es/.")
    if not path.is_file():
        raise ToolError(f"{argument}: indica un archivo dentro de data/es/.")
    return path


_MATH_FUNCTIONS = {
    "Abs", "Float", "Integer", "Rational", "cos", "exp", "factorial", "log", "root", "sin", "sqrt", "tan",
}
_MATH_NODES = (
    ast.Expression, ast.BinOp, ast.UnaryOp, ast.Name, ast.Load,
    ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.BitXor, ast.UAdd, ast.USub,
)


def _is_math_expression(value: str) -> bool:
    # The verifier passes these strings to sympify, which evaluates Python expressions.
    try:
        tree = ast.parse(value.strip(), mode="eval")
    except (SyntaxError, ValueError):
        return False
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _MATH_FUNCTIONS:
            continue
        if isinstance(node, ast.Constant) and type(node.value) in (int, float, complex):
            continue
        if not isinstance(node, _MATH_NODES):
            return False
    return True


def _load_checks(path: Path) -> dict[str, str]:
    checks = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(checks, dict) or not all(
        isinstance(value, str) and _is_math_expression(value) for value in checks.values()
    ):
        raise ToolError("checks_path: se esperaba un JSON con identificadores y expresiones matemáticas de SymPy.")
    return checks


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True), structured_output=True)
def verify_bank(path: str, checks_path: str | None = None) -> dict[str, object]:
    """Verifica un banco bajo data/es/ y devuelve un informe sin el texto de las preguntas.

    Acepta rutas absolutas o relativas al directorio de trabajo. El JSON opcional de
    comprobaciones admite aritmética y funciones comunes de SymPy, como sqrt y Rational.
    """
    items_file = _data_path(path, "path")
    checks_file = _data_path(checks_path, "checks_path") if checks_path is not None else None

    try:
        items = verify.load_items(items_file)
        checks = _load_checks(checks_file) if checks_file is not None else {}
    except (OSError, ValueError, KeyError):
        raise ToolError("No se pudieron leer los archivos JSON del banco o de comprobaciones.") from None

    return verify.verify(items, checks)


@mcp.resource("skill://verify-items/SKILL.md", mime_type="text/markdown")
def verify_items_skill() -> str:
    """Guía para convertir y verificar el banco de preguntas."""
    return SKILL_PATH.read_text(encoding="utf-8")


if __name__ == "__main__":
    mcp.run()
