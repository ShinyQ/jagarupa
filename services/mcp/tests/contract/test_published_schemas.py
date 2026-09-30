"""T023: the published tool list equals the frozen contracts in contracts/mcp/."""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any

import pytest
from starlette.testclient import TestClient

from app.contracts import TOOL_NAMES, contracts_dir, normalize, tools_hash
from tests.conftest import REPO_ROOT
from tests.mcp_helpers import initialize, list_tools

FORBIDDEN = {"anyOf", "oneOf", "allOf", "not"}


def _frozen() -> list[dict[str, Any]]:
    directory = REPO_ROOT / "contracts" / "mcp"
    return [
        json.loads((directory / f"{name}.json").read_text(encoding="utf-8")) for name in TOOL_NAMES
    ]


def _composition_keys(node: Any) -> set[str]:
    if isinstance(node, dict):
        found = FORBIDDEN & node.keys()
        if isinstance(node.get("type"), list):
            found.add("type[]")
        for value in node.values():
            found |= _composition_keys(value)
        return found
    if isinstance(node, list):
        return set().union(*(_composition_keys(item) for item in node)) if node else set()
    return set()


def test_contracts_dir_resolves_to_repo() -> None:
    assert contracts_dir() == REPO_ROOT / "contracts" / "mcp"


def test_initialize_names_the_server(client: TestClient, workflow_headers: dict[str, str]) -> None:
    body = initialize(client, workflow_headers).json()
    assert body["result"]["serverInfo"]["name"] == "jagarupa"
    assert "tools" in body["result"]["capabilities"]


def test_tools_list_equals_frozen_contracts(
    client: TestClient, workflow_headers: dict[str, str]
) -> None:
    published = list_tools(client, workflow_headers)
    assert sorted(tool["name"] for tool in published) == sorted(TOOL_NAMES)
    assert normalize(published) == normalize(_frozen())


def test_hash_matches_tools_sha256(client: TestClient, workflow_headers: dict[str, str]) -> None:
    expected = (REPO_ROOT / "contracts" / "mcp" / "tools.sha256").read_text().strip()
    assert tools_hash(_frozen()) == expected
    assert tools_hash(list_tools(client, workflow_headers)) == expected


def test_annotations_as_specified(client: TestClient, workflow_headers: dict[str, str]) -> None:
    tools = {tool["name"]: tool for tool in list_tools(client, workflow_headers)}
    read = {
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": False,
    }
    assert tools["find_similar_assets"]["annotations"] == read
    assert tools["list_campaigns"]["annotations"] == read
    assert tools["save_asset"]["annotations"] == {**read, "readOnlyHint": False}
    assert "annotations" not in tools["validate_channel_spec"]


def test_published_schemas_are_flat(client: TestClient, workflow_headers: dict[str, str]) -> None:
    for tool in list_tools(client, workflow_headers):
        assert not _composition_keys(tool["inputSchema"]), tool["name"]
        assert not _composition_keys(tool["outputSchema"]), tool["name"]


def test_connection_callers_see_only_read_tools(
    client: TestClient, tenant_headers: dict[str, str]
) -> None:
    names = {tool["name"] for tool in list_tools(client, tenant_headers)}
    assert names == {"find_similar_assets", "list_campaigns", "validate_channel_spec"}


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_repo_mcp_schema_lint_passes() -> None:
    result = subprocess.run(
        ["node", "scripts/lint-mcp-schemas.mjs"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
