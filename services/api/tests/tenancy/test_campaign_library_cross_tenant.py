"""T045, T053 (FR-039, FR-041, FR-051): the seller campaign library (list, detail, similar,
style memory preview, pins) only ever shows the session tenant's data; ids of another tenant
behave like missing ids."""

from __future__ import annotations

import pytest

from app.campaign_library.style_memory import StyleBrief, StyleMemory
from app.core.errors import JrError
from tests.conftest import TENANT_A, TENANT_B
from tests.tenancy.cross_tenant_tools import FIXTURES, WEB_TOKEN, build_tool_env

A, B = FIXTURES[TENANT_A], FIXTURES[TENANT_B]


@pytest.fixture
async def tools():
    built = await build_tool_env()
    yield built
    await built.env.services.runs.shutdown()


def _client(tools):
    return tools.env.client_for(TENANT_A, token=WEB_TOKEN)


async def test_list_shows_own_campaigns_only(tools):
    async with _client(tools) as client:
        page = (await client.get("/api/v1/campaign-library/campaigns")).json()
    ids = [c["campaignId"] for c in page["items"]]
    assert A["campaign"] in ids and B["campaign"] not in ids
    assert page["total"] == len(ids) == 2
    assert ids == sorted(ids, key=lambda i: i.endswith("02"), reverse=True)


async def test_list_filters_and_paging(tools):
    async with _client(tools) as client:
        first = (await client.get("/api/v1/campaign-library/campaigns?limit=1")).json()
        second = (
            await client.get(
                f"/api/v1/campaign-library/campaigns?limit=1&cursor={first['nextCursor']}"
            )
        ).json()
        none = (await client.get("/api/v1/campaign-library/campaigns?occasion=lebaran")).json()
    assert len(first["items"]) == len(second["items"]) == 1
    assert first["items"][0]["campaignId"] != second["items"][0]["campaignId"]
    assert second["nextCursor"] == ""
    assert none["items"] == [] and none["total"] == 0


async def test_detail_of_foreign_campaign_is_not_found(tools):
    async with _client(tools) as client:
        own = await client.get(f"/api/v1/campaign-library/campaigns/{A['campaign']}")
        foreign = await client.get(f"/api/v1/campaign-library/campaigns/{B['campaign']}")
        missing = await client.get("/api/v1/campaign-library/campaigns/cr-01JMISSINGXXXXXXXXXXXX1")
    assert own.status_code == 200
    detail = own.json()
    assert detail["assets"][0]["baseAssetId"] == A["approved_base"]
    assert detail["actions"]["canReuseStyle"] is True
    assert foreign.status_code == missing.status_code == 404
    assert foreign.json()["error"]["code"] == missing.json()["error"]["code"]


async def test_similar_with_foreign_asset_is_not_found(tools):
    async with _client(tools) as client:
        foreign = await client.post(
            "/api/v1/campaign-library/similar", json={"assetId": B["approved_composed"]}
        )
        own = await client.post(
            "/api/v1/campaign-library/similar", json={"assetId": A["approved_composed"]}
        )
    assert foreign.status_code == 404
    items = own.json()["items"]
    assert items and all(i["assetId"].startswith("la-01JAPPCAAAA") for i in items)
    assert A["approved_composed"] not in {i["assetId"] for i in items}


async def test_demo_may_use_similar(tools):
    from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID

    async with tools.env.client_for(DEMO_TENANT_ID, DEMO_USER_ID, demo=True, token=WEB_TOKEN) as c:
        response = await c.post("/api/v1/campaign-library/similar", json={"queryText": "x"})
    assert response.status_code == 200


async def test_preview_refuses_foreign_pins(tools):
    async with _client(tools) as client:
        response = await client.get(
            "/api/v1/campaign-library/style-memory/preview",
            params={"brandId": A["brand"], "pinned": [B["approved_composed"]]},
        )
        own = await client.get(
            "/api/v1/campaign-library/style-memory/preview",
            params={"brandId": A["brand"], "pinned": [A["approved_composed"]]},
        )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "STYLE_REF_NOT_ELIGIBLE"
    refs = own.json()["refs"]
    assert refs[0] == {**refs[0], "assetId": A["approved_base"], "source": "pinned"}
    assert all(r["assetId"] != A["approved_composed"] for r in refs)


@pytest.mark.parametrize(
    ("pins", "brand", "code", "reason"),
    [
        ([B["approved_base"]], A["brand"], "STYLE_REF_NOT_ELIGIBLE", "not_found"),
        ([A["approved_base"]], "brand-other", "STYLE_REF_NOT_ELIGIBLE", "other_brand"),
        (
            ["la-01JAPPCAAAAAAAAAAAAAA01", "la-01JAPPCAAAAAAAAAAAAAA02", "la-01JX"],
            A["brand"],
            "STYLE_REF_LIMIT",
            None,
        ),
    ],
)
async def test_pin_validation(tools, pins, brand, code, reason):
    library = tools.env.services.campaign_library
    with pytest.raises(JrError) as err:
        await library.validate_pins(tools.env.ctx(TENANT_A), pins, brand)
    assert err.value.code == code
    if reason:
        assert err.value.details["reason"] == reason


async def test_deleted_base_is_not_eligible(tools):
    tools.repo.assets[(TENANT_A, A["approved_base"])]["status"] = "deleted"
    with pytest.raises(JrError) as err:
        await tools.env.services.campaign_library.validate_pins(
            tools.env.ctx(TENANT_A), [A["approved_composed"]], A["brand"]
        )
    assert err.value.details["reason"] == "deleted"


async def test_style_memory_returns_base_images_of_own_brand_only(tools):
    """T054, SC-008: pins and memory never yield a composed image or another tenant's asset."""
    library = tools.env.services.campaign_library
    refs = await StyleMemory(library).pick(
        tools.env.ctx(TENANT_A), StyleBrief(brand_id=A["brand"], sku_id=A["sku"]), 2
    )
    assert refs
    for ref in refs:
        record = tools.repo.assets[(TENANT_A, ref["assetId"])]
        assert record["approvedRole"] == "base" and record["brandId"] == A["brand"]
    other_brand = await StyleMemory(library).pick(
        tools.env.ctx(TENANT_A), StyleBrief(brand_id="brand-zzz"), 2
    )
    assert other_brand == []
