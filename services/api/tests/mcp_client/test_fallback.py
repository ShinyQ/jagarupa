"""T031 (FR-022, FR-023, FR-025): the api MCP client sends the workflow key and a tenant token,
checks the tool list hash, and falls back to in-process services on connect errors, 5xx, timeouts,
429 and hash drift without failing the call."""

from __future__ import annotations

import json

import httpx
import pytest

from app.campaign_library.config import TOOL_NAMES, tool_contract
from app.mcp_client.client import McpClient
from app.mcp_client.fallback import McpBackedServices
from app.mcp_client.token_issuer import TenantTokenIssuer, verify_token
from tests.conftest import TENANT_A
from tests.tenancy.cross_tenant_tools import FIXTURES, LocalSigner, StaticKeys, build_tool_env

A = FIXTURES[TENANT_A]


class FakeServer:
    def __init__(self, mode: str = "ok", tools: list | None = None) -> None:
        self.mode = mode
        self.tools = tools if tools is not None else [tool_contract(n) for n in TOOL_NAMES]
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.mode == "connect":
            raise httpx.ConnectError("down", request=request)
        if self.mode == "timeout":
            raise httpx.ReadTimeout("slow", request=request)
        if self.mode == "5xx":
            return httpx.Response(502)
        if self.mode == "429":
            return httpx.Response(429, headers={"Retry-After": "3"})
        body = json.loads(request.content)
        method = body["method"]
        if method == "notifications/initialized":
            return httpx.Response(202)
        if method == "initialize":
            result = {"protocolVersion": "2025-11-25", "capabilities": {}, "serverInfo": {}}
        elif method == "tools/list":
            result = {"tools": self.tools}
        else:
            name = body["params"]["name"]
            output = (
                {"results": [], "droppedForSafety": 0, "errorCode": ""}
                if name == "find_similar_assets"
                else {
                    "ok": True,
                    "finalAssetId": "fa-X",
                    "composedAssetId": A["composed"],
                    "campaignId": "",
                    "reviewStatus": "needs_review",
                    "version": 1,
                    "indexed": True,
                    "createdAt": "",
                    "errorCode": "",
                }
            )
            result = {
                "structuredContent": output,
                "content": [{"type": "text", "text": json.dumps(output)}],
            }
        return httpx.Response(200, json={"jsonrpc": "2.0", "id": body["id"], "result": result})


@pytest.fixture
async def tools():
    built = await build_tool_env()
    yield built
    await built.env.services.runs.shutdown()


def _services(tools, server: FakeServer, signer: LocalSigner) -> McpBackedServices:
    client = McpClient(
        "http://mcp/mcp",
        "workflow-key",
        TenantTokenIssuer(signer),
        transport=httpx.MockTransport(server),
    )
    services = tools.env.services
    return McpBackedServices(client, services.campaign_library, services.final_assets)


async def test_mcp_path_sends_key_and_valid_token(tools):
    signer = LocalSigner()
    server = FakeServer()
    services = _services(tools, server, signer)
    output, via = await services.save_asset(tools.env.ctx(TENANT_A), A["composed"], A["run"])
    assert via == "mcp" and output["ok"]
    for request in server.requests:
        assert request.headers["x-api-key"] == "workflow-key"
        verified = await verify_token(request.headers["x-jr-tenant-context"], StaticKeys(signer))
        assert verified.tenant_id == TENANT_A and verified.run_id == A["run"]
    methods = [json.loads(r.content)["method"] for r in server.requests]
    assert methods[:3] == ["initialize", "notifications/initialized", "tools/list"]


@pytest.mark.parametrize("mode", ["connect", "timeout", "5xx", "429"])
async def test_failures_fall_back_in_process(tools, mode, caplog):
    services = _services(tools, FakeServer(mode), LocalSigner())
    output, via = await services.save_asset(tools.env.ctx(TENANT_A), A["composed"], A["run"])
    assert via == "in_process"
    assert output["ok"] is True and output["errorCode"] == ""
    assert any("jagarupa.mcp.fallback" in r.message for r in caplog.records)
    found, via = await services.find_similar(
        tools.env.ctx(TENANT_A),
        {"queryText": "keripik", "assetId": "", "scope": "approved", "topK": 5},
        run_id=A["run"],
        brand_id=A["brand"],
    )
    assert via == "in_process" and found["errorCode"] == ""


async def test_hash_drift_disables_the_server(tools, caplog):
    drifted = [dict(tool_contract(n)) for n in TOOL_NAMES]
    drifted[0]["description"] = "changed"
    server = FakeServer(tools=drifted)
    services = _services(tools, server, LocalSigner())
    _, via = await services.save_asset(tools.env.ctx(TENANT_A), A["composed"], A["run"])
    assert via == "in_process"
    assert services.client.drifted
    assert any("jagarupa.mcp.hash_drift" in r.message for r in caplog.records)
    calls = len(server.requests)
    await services.save_asset(tools.env.ctx(TENANT_A), A["composed"], A["run"])
    assert len(server.requests) == calls  # never used again


async def test_token_is_cached_per_tenant_and_run(tools):
    issuer = TenantTokenIssuer(LocalSigner())
    ctx = tools.env.ctx(TENANT_A)
    first = await issuer.token(ctx, A["run"])
    assert await issuer.token(ctx, A["run"]) == first
    assert issuer.signed == 1
    await issuer.token(ctx, None)
    assert issuer.signed == 2


class BrokenSigner(LocalSigner):
    async def sign(self, digest: bytes) -> bytes:
        raise RuntimeError("key vault down")


async def test_signing_failure_falls_back(tools):
    services = _services(tools, FakeServer(), BrokenSigner())
    output, via = await services.save_asset(tools.env.ctx(TENANT_A), A["composed"], A["run"])
    assert via == "in_process" and output["ok"] is True
