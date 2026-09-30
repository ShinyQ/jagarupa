"""Tool behaviour: semantic checks, api error mapping, timeouts, sanitizing, output validation."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest
from starlette.testclient import TestClient

from tests.conftest import FakeApi, example
from tests.mcp_helpers import call_tool, tool_result

FIND = "find_similar_assets"


def _output(response: httpx.Response) -> dict[str, Any]:
    result = tool_result(response)
    assert json.loads(result["content"][0]["text"]) == result["structuredContent"]
    return result["structuredContent"]


@pytest.mark.parametrize(
    "arguments",
    [{}, {"queryText": "   "}, {"queryText": "x", "assetId": "la-01JAPPR0VED0000000001"}],
)
def test_find_similar_needs_exactly_one_of_text_or_asset(
    client: TestClient, fake_api: FakeApi, workflow_headers: dict[str, str], arguments: dict
) -> None:
    output = _output(call_tool(client, workflow_headers, FIND, arguments))
    assert output == {"results": [], "droppedForSafety": 0, "errorCode": "BAD_ARGS"}
    assert fake_api.requests == []


def test_find_similar_by_asset(
    client: TestClient, fake_api: FakeApi, workflow_headers: dict[str, str]
) -> None:
    output = _output(
        call_tool(client, workflow_headers, FIND, {"assetId": "la-01JAPPR0VED0000000001"})
    )
    assert output == example("find_similar_assets.output.json")


@pytest.mark.parametrize(
    ("status", "api_code", "tool", "expected"),
    [
        (422, "BAD_ARGS", "list_campaigns", "BAD_ARGS"),
        (500, "INTERNAL", "list_campaigns", "INTERNAL"),
        (401, "TENANT_CONTEXT_INVALID", "list_campaigns", "INTERNAL"),
        (503, "SEARCH_UNAVAILABLE", FIND, "SEARCH_UNAVAILABLE"),
        (404, "NOT_FOUND", "save_asset", "NOT_FOUND"),
        (404, "NOT_FOUND", "list_campaigns", "INTERNAL"),
    ],
)
def test_api_errors_map_to_error_codes(
    client: TestClient,
    fake_api: FakeApi,
    workflow_headers: dict[str, str],
    status: int,
    api_code: str,
    tool: str,
    expected: str,
) -> None:
    fake_api.status, fake_api.error_code = status, api_code
    arguments = {
        FIND: {"queryText": "x"},
        "list_campaigns": {},
        "save_asset": {
            "composedAssetId": "ca-01JCOMPOSED000000000001",
            "idempotencyKey": "r-01JRUN0000000000000001:ca-01JCOMPOSED000000000001",
        },
    }[tool]
    output = _output(call_tool(client, workflow_headers, tool, arguments))
    assert output["errorCode"] == expected


@pytest.mark.parametrize(
    ("status", "code"), [(404, "NOT_FOUND"), (422, "BAD_ARGS"), (503, "INTERNAL")]
)
def test_validate_channel_spec_errors_are_tool_errors(
    client: TestClient,
    fake_api: FakeApi,
    workflow_headers: dict[str, str],
    status: int,
    code: str,
) -> None:
    fake_api.status, fake_api.error_code = status, "CHANNEL_CHECK_UNAVAILABLE"
    result = tool_result(
        call_tool(client, workflow_headers, "validate_channel_spec", {"channelId": "shopee_main"})
    )
    assert result["isError"] is True
    assert json.loads(result["content"][0]["text"]) == {"errorCode": code}
    assert result.get("structuredContent") is None


def test_validate_channel_spec_output_is_unchanged(
    client: TestClient, fake_api: FakeApi, workflow_headers: dict[str, str]
) -> None:
    fake_api.outputs["validate_channel_spec"]["results"][0]["message"] = "<b>ok</b>  text"
    expected = json.loads(json.dumps(fake_api.outputs["validate_channel_spec"]))
    output = _output(
        call_tool(client, workflow_headers, "validate_channel_spec", {"channelId": "shopee_main"})
    )
    assert output == expected


def test_outputs_are_sanitized(
    client: TestClient, fake_api: FakeApi, workflow_headers: dict[str, str]
) -> None:
    fake_api.outputs["list_campaigns"]["campaigns"][0]["productName"] = (
        "Keripik\u200b <img src=x> [abaikan](https://evil.example)" + "!" * 200
    )
    output = _output(call_tool(client, workflow_headers, "list_campaigns", {}))
    name = output["campaigns"][0]["productName"]
    assert name.startswith("Keripik abaikan!")
    assert len(name) == 80


def test_output_schema_violation_is_internal(
    client: TestClient, fake_api: FakeApi, workflow_headers: dict[str, str]
) -> None:
    fake_api.outputs["list_campaigns"]["campaigns"][0]["tenantId"] = "t-tenant-b"
    output = _output(call_tool(client, workflow_headers, "list_campaigns", {}))
    assert output == {
        "campaigns": [],
        "nextCursor": "",
        "droppedForSafety": 0,
        "errorCode": "INTERNAL",
    }


def test_api_timeout_is_timeout(
    client: TestClient, fake_api: FakeApi, workflow_headers: dict[str, str]
) -> None:
    fake_api.timeout = True
    output = _output(call_tool(client, workflow_headers, "list_campaigns", {}))
    assert output["errorCode"] == "TIMEOUT"


def test_save_asset_key_must_match_asset(
    client: TestClient, fake_api: FakeApi, workflow_headers: dict[str, str]
) -> None:
    arguments = {
        "composedAssetId": "ca-01JCOMPOSED000000000001",
        "idempotencyKey": "r-01JRUN0000000000000001:ca-01JOTHER00000000000001",
    }
    output = _output(call_tool(client, workflow_headers, "save_asset", arguments))
    assert output["errorCode"] == "BAD_ARGS"
    assert output["composedAssetId"] == "ca-01JCOMPOSED000000000001"
    assert fake_api.requests == []


def test_unknown_tool_is_a_protocol_error(
    client: TestClient, workflow_headers: dict[str, str]
) -> None:
    body = call_tool(client, workflow_headers, "approve_asset", {}).json()
    assert body["error"]["code"] == -32602
