"""T025: tenant resolution matrix. Every refusal happens before any api call."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from starlette.testclient import TestClient

from app.auth.token import TokenError, TokenVerifier
from tests.conftest import (
    KEY_ID,
    TENANT_A,
    TENANT_KEY_A,
    TENANT_KEY_A_OLD,
    FakeApi,
    SignerKeys,
    example,
)
from tests.mcp_helpers import call_tool, initialize, rpc, tool_result

LIST_ARGS: dict[str, Any] = {}


def _unauthorized(response: Any) -> None:
    assert response.status_code == 401
    assert response.json() == {"error": {"code": "UNAUTHENTICATED", "message": "unauthorized"}}


@pytest.mark.parametrize("headers", [{}, {"x-api-key": ""}, {"x-api-key": "wrong"}])
def test_missing_or_wrong_key(
    client: TestClient, fake_api: FakeApi, headers: dict[str, str]
) -> None:
    _unauthorized(call_tool(client, headers, "list_campaigns", LIST_ARGS))
    assert fake_api.requests == []


@pytest.mark.parametrize("key", ["wf-new", "wf-old"])
def test_workflow_rotation_window(
    client: TestClient, make_token: Callable[..., str], key: str
) -> None:
    headers = {"x-api-key": key, "x-jr-tenant-context": make_token()}
    assert initialize(client, headers).status_code == 200


@pytest.mark.parametrize("key", [TENANT_KEY_A, TENANT_KEY_A_OLD])
def test_tenant_key_rotation_window(client: TestClient, key: str) -> None:
    assert initialize(client, {"x-api-key": key}).status_code == 200


def test_wrong_host_is_421(client: TestClient, workflow_headers: dict[str, str]) -> None:
    response = call_tool(
        client, {**workflow_headers, "host": "evil.example"}, "list_campaigns", LIST_ARGS
    )
    assert response.status_code == 421


def test_browser_origin_is_refused(client: TestClient, workflow_headers: dict[str, str]) -> None:
    response = initialize(client, {**workflow_headers, "origin": "https://testserver"})
    assert response.status_code == 403


def test_workflow_without_token(client: TestClient, fake_api: FakeApi) -> None:
    _unauthorized(call_tool(client, {"x-api-key": "wf-new"}, "list_campaigns", LIST_ARGS))
    assert fake_api.requests == []


def _bad_tokens(make_token: Callable[..., str]) -> dict[str, str]:
    now = int(time.time())
    return {
        "expired": make_token(iat=now - 400, nbf=now - 400, exp=now - 100),
        "not_yet_valid": make_token(iat=now + 100, nbf=now + 100, exp=now + 350),
        "wrong_audience": make_token(aud="jr-api"),
        "wrong_issuer": make_token(iss="jr-web"),
        "wrong_class": make_token(cls="connection"),
        "lifetime_too_long": make_token(exp=now + 900),
        "missing_jti": make_token(jti=None),
        "bad_tenant": make_token(tid="T_bad"),
        "wrong_type": make_token(typ="JWT"),
        "foreign_kid": make_token(kid="https://kv-evil.vault.azure.net/keys/signer/v2"),
        "unknown_version": make_token(kid=f"{KEY_ID}/v9"),
        "wrong_signature": make_token(private=ec.generate_private_key(ec.SECP256R1())),
        "garbage": "not.a.token",
    }


@pytest.mark.parametrize(
    "case",
    [
        "expired",
        "not_yet_valid",
        "wrong_audience",
        "wrong_issuer",
        "wrong_class",
        "lifetime_too_long",
        "missing_jti",
        "bad_tenant",
        "wrong_type",
        "foreign_kid",
        "unknown_version",
        "wrong_signature",
        "garbage",
    ],
)
def test_invalid_tokens_are_401(
    client: TestClient, fake_api: FakeApi, make_token: Callable[..., str], case: str
) -> None:
    token = _bad_tokens(make_token)[case]
    headers = {"x-api-key": "wf-new", "x-jr-tenant-context": token}
    _unauthorized(call_tool(client, headers, "list_campaigns", LIST_ARGS))
    assert fake_api.requests == []


def test_previous_key_version_is_accepted(
    client: TestClient, make_token: Callable[..., str]
) -> None:
    headers = {"x-api-key": "wf-new", "x-jr-tenant-context": make_token(version="v1")}
    assert tool_result(call_tool(client, headers, "list_campaigns", LIST_ARGS))


@pytest.mark.anyio
async def test_unknown_kid_refreshes_once(
    signer: SignerKeys, make_token: Callable[..., str]
) -> None:
    now = [1000.0]
    verifier = TokenVerifier(KEY_ID, signer, clock=lambda: now[0])
    await verifier.refresh()
    assert signer.loads == 1
    # Rotation: a new version appears in Key Vault after the last load.
    signer.private["v3"] = ec.generate_private_key(ec.SECP256R1())
    now[0] += 60
    context = await verifier.verify(make_token(version="v3"))
    assert context.tenant_id == TENANT_A
    assert signer.loads == 2
    # A still unknown version triggers at most one (throttled) refresh and is refused.
    with pytest.raises(TokenError):
        await verifier.verify(make_token(kid=f"{KEY_ID}/v9"))
    assert signer.loads == 2


def test_tenant_key_with_token_is_ambiguous(
    client: TestClient, fake_api: FakeApi, make_token: Callable[..., str]
) -> None:
    headers = {"x-api-key": TENANT_KEY_A, "x-jr-tenant-context": make_token()}
    _unauthorized(call_tool(client, headers, "list_campaigns", LIST_ARGS))
    assert fake_api.requests == []


def test_tenant_key_calling_save_asset_is_not_allowed(
    client: TestClient, fake_api: FakeApi, tenant_headers: dict[str, str]
) -> None:
    arguments = {
        "composedAssetId": "ca-01JCOMPOSED000000000001",
        "idempotencyKey": "r-01JRUN0000000000000001:ca-01JCOMPOSED000000000001",
    }
    result = tool_result(call_tool(client, tenant_headers, "save_asset", arguments))
    assert result["structuredContent"] == example("save_asset.refused-connection.output.json")
    assert fake_api.requests == []


@pytest.mark.parametrize(
    "arguments",
    [
        {"tenantId": "t-tenant-b"},
        {"tid": "t-tenant-b"},
        {"search": "x", "unexpected": 1},
        {"limit": 0},
        {"channelId": "BAD CHANNEL"},
    ],
)
def test_undeclared_or_invalid_arguments_are_bad_args(
    client: TestClient,
    fake_api: FakeApi,
    workflow_headers: dict[str, str],
    arguments: dict[str, Any],
) -> None:
    result = tool_result(call_tool(client, workflow_headers, "list_campaigns", arguments))
    assert result["structuredContent"]["errorCode"] == "BAD_ARGS"
    assert result["structuredContent"]["campaigns"] == []
    assert fake_api.requests == []


def test_oversized_body_is_413(client: TestClient, workflow_headers: dict[str, str]) -> None:
    payload = "x" * (4 * 1024 * 1024 + 1)
    response = client.post(
        "/mcp",
        content=payload,
        headers={**workflow_headers, "content-type": "application/json"},
    )
    assert response.status_code == 413


def test_oversized_body_refused_before_auth(client: TestClient) -> None:
    payload = "x" * (4 * 1024 * 1024 + 1)
    response = client.post("/mcp", content=payload, headers={"content-type": "application/json"})
    assert response.status_code == 413


def test_valid_workflow_call_reaches_the_api(
    client: TestClient, fake_api: FakeApi, workflow_headers: dict[str, str]
) -> None:
    result = tool_result(call_tool(client, workflow_headers, "list_campaigns", LIST_ARGS))
    assert result["structuredContent"] == example("list_campaigns.output.json")
    assert len(fake_api.requests) == 1
    assert fake_api.requests[0].headers["x-jr-tool-tenant"] == TENANT_A


def test_rpc_helper_sanity(client: TestClient, workflow_headers: dict[str, str]) -> None:
    assert rpc(client, workflow_headers, "ping", {}).status_code == 200
