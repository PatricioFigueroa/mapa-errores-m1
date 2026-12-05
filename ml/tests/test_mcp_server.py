import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from mcp import Client
from mcp.types import TextContent, TextResourceContents

from mapa_errores.mcp_server import mcp

DATA_DIR = Path(__file__).resolve().parents[2] / "data" / "es"
SKILL_URI = "skill://verify-items/SKILL.md"

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def items_path():
    with TemporaryDirectory(dir=DATA_DIR) as directory:
        path = Path(directory) / "items.json"
        items = [{"id": "TEST-01", "answer": "A", "options": {"A": "$5$", "B": "$5$", "C": "$3$", "D": "$2$"}}]
        path.write_text(json.dumps(items), encoding="utf-8")
        yield path


async def test_verify_bank_reports_duplicate_options(items_path):
    async with Client(mcp) as client:
        tools = await client.list_tools()
        assert any(tool.name == "verify_bank" for tool in tools.tools)

        result = await client.call_tool("verify_bank", {"path": str(items_path)})

    assert not result.is_error
    report = result.structured_content
    assert report["items_with_errors"] == 1
    assert report["items_with_expected_value"] == 0
    assert report["findings"] == [
        {"id": "TEST-01", "code": "DUPLICATE_OPTIONS", "severity": "error", "letters": "AB"}
    ]


async def test_verify_bank_uses_checks_file(items_path):
    checks_path = items_path.with_name("checks.json")
    checks_path.write_text(json.dumps({"TEST-01": "sqrt(3**2 + 4**2)"}), encoding="utf-8")

    async with Client(mcp) as client:
        result = await client.call_tool("verify_bank", {"path": str(items_path), "checks_path": str(checks_path)})

    assert not result.is_error
    assert result.structured_content["items_with_expected_value"] == 1


async def test_verify_bank_refuses_paths_outside_data(items_path, tmp_path):
    outside = tmp_path / "outside.json"
    outside.write_text("{}", encoding="utf-8")
    traversal = items_path.parent / ".." / ".." / "outside.json"

    async with Client(mcp) as client:
        for path in (outside, traversal):
            result = await client.call_tool("verify_bank", {"path": str(path)})
            assert result.is_error
            assert isinstance(result.content[0], TextContent)
            assert "data/es/" in result.content[0].text

        result = await client.call_tool("verify_bank", {"path": str(items_path), "checks_path": str(outside)})
        assert result.is_error
        assert isinstance(result.content[0], TextContent)
        assert "checks_path" in result.content[0].text
        assert "data/es/" in result.content[0].text


async def test_verify_bank_refuses_symlink_to_outside_data(items_path, tmp_path):
    outside = tmp_path / "outside.json"
    outside.write_text("[]", encoding="utf-8")
    link = items_path.with_name("link.json")
    try:
        link.symlink_to(outside)
    except OSError as error:
        if getattr(error, "winerror", None) != 1314:
            raise
        pytest.skip("Creating symlinks requires additional privileges on this Windows host")

    async with Client(mcp) as client:
        result = await client.call_tool("verify_bank", {"path": str(link)})

    assert result.is_error
    assert isinstance(result.content[0], TextContent)
    assert "data/es/" in result.content[0].text


async def test_verify_bank_rejects_non_math_checks(items_path):
    checks_path = items_path.with_name("checks.json")
    async with Client(mcp) as client:
        for value in ("len([1, 2, 3, 4, 5])", "sqrt()"):
            checks_path.write_text(json.dumps({"TEST-01": value}), encoding="utf-8")
            result = await client.call_tool("verify_bank", {"path": str(items_path), "checks_path": str(checks_path)})
            assert result.is_error
            assert isinstance(result.content[0], TextContent)
            assert "expresiones matemáticas" in result.content[0].text
            assert value not in result.content[0].text


async def test_skill_is_listed_and_reads_markdown_from_another_directory(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    async with Client(mcp) as client:
        resources = await client.list_resources()
        assert any(str(resource.uri) == SKILL_URI and resource.mime_type == "text/markdown" for resource in resources.resources)
        result = await client.read_resource(SKILL_URI)

    (content,) = result.contents
    assert isinstance(content, TextResourceContents)
    assert content.mime_type == "text/markdown"
    assert content.text.startswith("---")
