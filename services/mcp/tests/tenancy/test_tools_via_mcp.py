"""T043 (MCP side): the forwarded tenant comes only from the token or the key mapping."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from starlette.testclient import TestClient

from tests.conftest import RUN_ID, TENANT_A, TENANT_B, TENANT_KEY_B, FakeApi
from tests.mcp_helpers import call_tool, tool_result

TOOL_ARGS: dict[str, dict[str, Any]] = {
    "find_similar_assets": {"queryText": "keripik pedas"},
    "list_campaigns": {"search": "keripik"},
    "validate_channel_spec": {"channelId": "shopee_main", "imageRef": "images/a.png"},
    "save_asset": {
        "composedAssetId": "ca-01JCOMPOSED000000000001",
        "idempotencyKey": "r-01JRUN0000000000000001:ca-01JCOMPOSED000000000001",
    },
}
READ_TOOLS = ["find_similar_assets", "list_campaigns", "validate_channel_spec"]


@pytest.mark.parametrize("tool", list(TOOL_ARGS))
def test_workflow_tenant_comes_from_the_token(
    client: TestClient, fake_api: FakeApi, make_token: Callable[..., str], tool: str
) -> None:
    token = make_token(tid=TENANT_B)
    headers = {"x-api-key": "wf-new", "x-jr-tenant-context": token, "traceparent": _TP}
    result = tool_result(call_tool(client, headers, tool, TOOL_ARGS[tool]))
    assert not result.get("isError")
    [request] = fake_api.requests
    assert request.url.path == f"/internal/v1/tools/{tool}"
    assert request.headers["x-jr-tool-tenant"] == TENANT_B
    assert request.headers["x-jr-tool-caller-class"] == "workflow"
    assert request.headers["x-jr-run-id"] == RUN_ID
    assert request.headers["x-jr-tenant-context"] == token
    assert request.headers["authorization"] == "Bearer entra-test-token"
    assert request.headers["traceparent"].split("-")[1] == _TP.split("-")[1]
    assert request.headers["x-request-id"]
    assert TENANT_A not in request.content.decode()


@pytest.mark.parametrize("tool", READ_TOOLS)
def test_connection_tenant_comes_from_the_key(
    client: TestClient, fake_api: FakeApi, tool: str
) -> None:
    result = tool_result(call_tool(client, {"x-api-key": TENANT_KEY_B}, tool, TOOL_ARGS[tool]))
    assert not result.get("isError")
    [request] = fake_api.requests
    assert request.headers["x-jr-tool-tenant"] == TENANT_B
    assert request.headers["x-jr-tool-caller-class"] == "connection"
    assert "x-jr-tenant-context" not in request.headers
    assert "x-jr-run-id" not in request.headers


@pytest.mark.parametrize("tool", list(TOOL_ARGS))
@pytest.mark.parametrize("field", ["tenantId", "tenant", "tid", "x-jr-tool-tenant"])
def test_tenant_like_arguments_never_reach_the_api(
    client: TestClient,
    fake_api: FakeApi,
    workflow_headers: dict[str, str],
    tool: str,
    field: str,
) -> None:
    arguments = {**TOOL_ARGS[tool], field: TENANT_B}
    result = tool_result(call_tool(client, workflow_headers, tool, arguments))
    if tool == "validate_channel_spec":
        assert result["isError"] is True
        assert result["content"][0]["text"] == '{"errorCode": "BAD_ARGS"}'
    else:
        assert result["structuredContent"]["errorCode"] == "BAD_ARGS"
    assert fake_api.requests == []


def test_forwarded_body_has_defaults_applied(
    client: TestClient, fake_api: FakeApi, workflow_headers: dict[str, str]
) -> None:
    call_tool(client, workflow_headers, "find_similar_assets", {"queryText": "keripik"})
    import json

    body = json.loads(fake_api.requests[0].content)
    assert body == {
        "queryText": "keripik",
        "assetId": "",
        "scope": "approved",
        "channelId": "",
        "occasion": "",
        "skuId": "",
        "excludeCampaignId": "",
        "topK": 5,
    }


_TP = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01"
