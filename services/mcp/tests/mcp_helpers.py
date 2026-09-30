from __future__ import annotations

from typing import Any

import httpx
from starlette.testclient import TestClient

# The api client speaks the initialize handshake; newer revisions drop initialize.
PROTOCOL_VERSION = "2025-11-25"
HEADERS = {"accept": "application/json, text/event-stream", "content-type": "application/json"}


def rpc(
    client: TestClient,
    headers: dict[str, str],
    method: str,
    params: dict[str, Any],
    id_: int = 1,
) -> httpx.Response:
    return client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": id_, "method": method, "params": params},
        headers={**HEADERS, "mcp-protocol-version": PROTOCOL_VERSION, **headers},
    )


def initialize(client: TestClient, headers: dict[str, str]) -> httpx.Response:
    return rpc(
        client,
        headers,
        "initialize",
        {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "jr-tests", "version": "0.0.0"},
        },
    )


def list_tools(client: TestClient, headers: dict[str, str]) -> list[dict[str, Any]]:
    assert initialize(client, headers).status_code == 200
    response = rpc(client, headers, "tools/list", {}, 2)
    assert response.status_code == 200, response.text
    body = response.json()
    assert "error" not in body, body
    return body["result"]["tools"]


def call_tool(
    client: TestClient, headers: dict[str, str], name: str, arguments: dict[str, Any]
) -> httpx.Response:
    return rpc(client, headers, "tools/call", {"name": name, "arguments": arguments}, 3)


def tool_result(response: httpx.Response) -> dict[str, Any]:
    assert response.status_code == 200, response.text
    body = response.json()
    assert "error" not in body, body
    return body["result"]
