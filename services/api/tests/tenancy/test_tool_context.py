"""T026 (FR-014, FR-010): the internal tool channel accepts only the MCP identity, re-verifies the
workflow token, refuses ambiguous callers and suspended tenants; the MCP identity is refused on
every public route."""

from __future__ import annotations

import time

import pytest

from tests.conftest import TENANT_A
from tests.tenancy.cross_tenant_tools import (
    MCP_TOKEN,
    WEB_TOKEN,
    LocalSigner,
    build_tool_env,
    forge_token,
)


@pytest.fixture
async def tools():
    built = await build_tool_env()
    yield built
    await built.env.services.runs.shutdown()


async def _call(tools, headers, name="list_campaigns"):
    async with tools.env.client_for(token=None) as client:
        return await client.post(f"/internal/v1/tools/{name}", json={}, headers=headers)


def _headers(bearer=MCP_TOKEN, cls="workflow", token=None, tenant=TENANT_A):
    headers = {
        "Authorization": f"Bearer {bearer}",
        "X-JR-Tool-Tenant": tenant,
        "X-JR-Tool-Caller-Class": cls,
    }
    if token:
        headers["X-JR-Tenant-Context"] = token
    return headers


async def test_web_identity_refused_on_internal_routes(tools):
    response = await _call(tools, _headers(bearer=WEB_TOKEN, cls="connection"))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "TOOL_CALLER_FORBIDDEN"


async def test_mcp_identity_refused_on_public_routes(tools):
    async with tools.env.client_for(token=MCP_TOKEN) as client:
        response = await client.get("/api/v1/campaign-library/campaigns")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "TOOL_CALLER_FORBIDDEN"


async def test_missing_bearer_refused(tools):
    headers = _headers(cls="connection")
    headers.pop("Authorization")
    assert (await _call(tools, headers)).status_code == 401


async def test_workflow_without_token_refused(tools):
    response = await _call(tools, _headers())
    assert response.json()["error"]["code"] == "TENANT_CONTEXT_INVALID"


async def test_workflow_token_tid_mismatch_refused(tools):
    token = forge_token(tools.signer, tid="t-umkm-bravo")
    response = await _call(tools, _headers(token=token))
    assert response.json()["error"]["code"] == "TENANT_CONTEXT_INVALID"


@pytest.mark.parametrize(
    "claims",
    [
        lambda now: {"aud": "someone-else"},
        lambda now: {"cls": "connection"},
        lambda now: {"iss": "jr-web"},
        lambda now: {"exp": now - 120},
        lambda now: {"nbf": now + 120},
        lambda now: {"exp": now + 3600},
    ],
    ids=["audience", "class", "issuer", "expired", "not-yet-valid", "lifetime"],
)
async def test_invalid_workflow_tokens_refused(tools, claims):
    token = forge_token(tools.signer, **claims(int(time.time())))
    response = await _call(tools, _headers(token=token))
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "TENANT_CONTEXT_INVALID"


async def test_foreign_signing_key_refused(tools):
    response = await _call(tools, _headers(token=forge_token(LocalSigner())))
    assert response.json()["error"]["code"] == "TENANT_CONTEXT_INVALID"


async def test_connection_with_token_is_ambiguous(tools):
    token = await tools.token(TENANT_A)
    response = await _call(tools, _headers(cls="connection", token=token))
    assert response.json()["error"]["code"] == "TENANT_CONTEXT_INVALID"


async def test_valid_workflow_token_accepted(tools):
    response = await _call(tools, _headers(token=await tools.token(TENANT_A)))
    assert response.status_code == 200


async def test_suspended_tenant_refused(tools):
    tools.env.tenants.tenants[TENANT_A]["status"] = "suspended"
    response = await _call(tools, _headers(cls="connection"))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "TENANT_FORBIDDEN"


async def test_connection_cannot_save(tools):
    response = await tools.tool(
        "save_asset",
        {
            "composedAssetId": "ca-01JXXXXXXXXXXXXXXXXXXX01",
            "idempotencyKey": "r-01JXXXXXXXXXXX:ca-01JXXXXXXXXXXXXXXXXXXX01",
        },
        caller_class="connection",
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "TOOL_CALLER_FORBIDDEN"


async def test_undeclared_or_tenant_argument_refused(tools):
    response = await tools.tool("list_campaigns", {"tenantId": "t-umkm-bravo"})
    assert response.status_code == 422
