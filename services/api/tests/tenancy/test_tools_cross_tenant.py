"""FR-015, FR-051 (T030, T042): every tool, called for tenant A (token or tenant key), can never
read, find, save or validate tenant B data; a foreign id behaves exactly like a missing id and
every search carries A's tenant filter."""

from __future__ import annotations

import pytest

from app.campaign_library import channel_check
from app.core.errors import JrError
from tests.conftest import TENANT_A, TENANT_B
from tests.tenancy.cross_tenant_tools import FIXTURES, build_tool_env

A, B = FIXTURES[TENANT_A], FIXTURES[TENANT_B]
CLASSES = ["workflow", "connection"]


@pytest.fixture
async def tools():
    built = await build_tool_env()
    yield built
    await built.env.services.runs.shutdown()


def _similar(**kw):
    return {"queryText": "", "assetId": "", "scope": "approved", **kw}


async def test_save_asset_foreign_composed_asset_is_not_found(tools):
    body = {"composedAssetId": B["composed"], "idempotencyKey": f"{B['run']}:{B['composed']}"}
    response = await tools.tool("save_asset", body, run_id=A["run"])
    assert response.status_code == 200
    assert response.json()["errorCode"] == "NOT_FOUND"
    missing = {
        "composedAssetId": "ca-01JMISSINGXXXXXXXXXXXX1",
        "idempotencyKey": f"{A['run']}:ca-01JMISSINGXXXXXXXXXXXX1",
    }
    missing_out = (await tools.tool("save_asset", missing, run_id=A["run"])).json()
    assert missing_out == {**response.json(), "composedAssetId": missing["composedAssetId"]}
    assert not [k for k in tools.repo.assets if k[0] == TENANT_B and k[1].startswith("fa-")]


async def test_save_asset_own_composed_asset_saves(tools):
    body = {"composedAssetId": A["composed"], "idempotencyKey": f"{A['run']}:{A['composed']}"}
    response = await tools.tool("save_asset", body, run_id=A["run"])
    out = response.json()
    assert out["ok"] is True and out["errorCode"] == ""
    assert out["campaignId"] == A["campaign"]
    assert all(doc["tenantId"] == TENANT_A for doc in tools.search.upserts)


@pytest.mark.parametrize("caller_class", CLASSES)
async def test_find_similar_foreign_asset_is_asset_not_found(tools, caller_class):
    for scope in ("approved", "saved"):
        response = await tools.tool(
            "find_similar_assets",
            _similar(assetId=B["approved_composed"], scope=scope),
            caller_class=caller_class,
        )
        assert response.status_code == 200
        assert response.json()["errorCode"] == "ASSET_NOT_FOUND"
    assert tools.search.filters
    assert all(f.startswith(f"tenantId eq '{TENANT_A}'") for f in tools.search.filters)


@pytest.mark.parametrize("caller_class", CLASSES)
async def test_find_similar_text_returns_own_tenant_only(tools, caller_class):
    response = await tools.tool(
        "find_similar_assets", _similar(queryText="keripik"), caller_class=caller_class
    )
    out = response.json()
    ids = {r["assetId"] for r in out["results"]}
    assert ids and ids <= {k for (t, k) in tools.repo.assets if t == TENANT_A}
    assert all(r["role"] == "composed" for r in out["results"])
    assert all(f.startswith(f"tenantId eq '{TENANT_A}'") for f in tools.search.filters)


async def test_find_similar_library_scope_without_library_is_unavailable(tools):
    response = await tools.tool("find_similar_assets", _similar(queryText="x", scope="library"))
    assert response.json()["errorCode"] == "SEARCH_UNAVAILABLE"


@pytest.mark.parametrize("caller_class", CLASSES)
async def test_list_campaigns_lists_own_tenant_only(tools, caller_class):
    response = await tools.tool("list_campaigns", {}, caller_class=caller_class)
    out = response.json()
    assert out["errorCode"] == ""
    campaign_ids = {c["campaignId"] for c in out["campaigns"]}
    assert A["campaign"] in campaign_ids
    assert not any(c.startswith(B["campaign"][:-2]) for c in campaign_ids)
    assert set(tools.repo.tenants_seen) == {TENANT_A}


@pytest.mark.parametrize("caller_class", CLASSES)
async def test_list_campaigns_foreign_sku_filter_is_empty(tools, caller_class):
    response = await tools.tool("list_campaigns", {"skuId": B["sku"]}, caller_class=caller_class)
    assert response.json()["campaigns"] == []


class _Check:
    def __init__(self) -> None:
        self.tenants: list[str] = []

    async def validate(self, ctx, request):
        self.tenants.append(ctx.tenant_id)
        if request.get("composedAssetId") and request["composedAssetId"] != A["composed"]:
            raise JrError("NOT_FOUND")
        ref = request.get("imageRef") or ""
        if ".." in ref or ref.startswith("/") or ref.startswith(TENANT_B):
            raise JrError("NOT_FOUND")
        return {
            "channelId": request["channelId"],
            "catalogVersion": 1,
            "packVerified": True,
            "summary": "pass",
            "results": [],
        }


@pytest.mark.parametrize("caller_class", CLASSES)
@pytest.mark.parametrize(
    "extra",
    [
        {"composedAssetId": B["composed"]},
        {"imageRef": "../t-umkm-bravo/library/x.jpg"},
        {"imageRef": f"{TENANT_B}/library/x.jpg"},
    ],
    ids=["foreign-composed", "path-traversal", "foreign-prefix"],
)
async def test_validate_channel_spec_foreign_refs_not_found(tools, caller_class, extra):
    check = _Check()
    channel_check.register(check)
    try:
        response = await tools.tool(
            "validate_channel_spec",
            {"channelId": "shopee_main", **extra},
            caller_class=caller_class,
        )
    finally:
        channel_check.register(None)
    assert response.status_code == 404
    assert check.tenants == [TENANT_A]


async def test_workflow_token_for_b_cannot_act_as_a(tools):
    response = await tools.tool("list_campaigns", {}, tenant=TENANT_A, token_tenant=TENANT_B)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "TENANT_CONTEXT_INVALID"
