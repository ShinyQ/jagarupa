from __future__ import annotations

from typing import Any

from starlette.testclient import TestClient

from tests.mcp_helpers import initialize, rpc

FORBIDDEN = {"anyOf", "oneOf", "allOf"}


def _composition_keys(node: Any) -> set[str]:
    if isinstance(node, dict):
        found = FORBIDDEN & node.keys()
        for value in node.values():
            found |= _composition_keys(value)
        return found
    if isinstance(node, list):
        return set().union(*(_composition_keys(item) for item in node)) if node else set()
    return set()


def _tools(client: TestClient) -> list[dict[str, Any]]:
    assert initialize(client, "new").status_code == 200
    response = rpc(client, "new", "tools/list", {}, 2)
    assert response.status_code == 200
    body = response.json()
    assert "error" not in body, body
    return body["result"]["tools"]


def test_tools_list_is_empty(client: TestClient) -> None:
    assert _tools(client) == []


def test_tool_input_schemas_are_flat(client: TestClient) -> None:
    for tool in _tools(client):
        assert not _composition_keys(tool.get("inputSchema", {})), tool["name"]
