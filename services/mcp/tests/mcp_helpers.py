from __future__ import annotations

from typing import Any

import httpx
from starlette.testclient import TestClient

# Session handshake (initialize, then tools/list); newer revisions drop initialize.
PROTOCOL_VERSION = "2025-11-25"
HEADERS = {"accept": "application/json, text/event-stream", "content-type": "application/json"}


def rpc(
    client: TestClient, key: str, method: str, params: dict[str, Any], id_: int
) -> httpx.Response:
    return client.post(
        "/mcp",
        json={"jsonrpc": "2.0", "id": id_, "method": method, "params": params},
        headers={**HEADERS, "x-api-key": key, "mcp-protocol-version": PROTOCOL_VERSION},
    )


def initialize(client: TestClient, key: str) -> httpx.Response:
    return rpc(
        client,
        key,
        "initialize",
        {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "jr-tests", "version": "0.0.0"},
        },
        1,
    )
