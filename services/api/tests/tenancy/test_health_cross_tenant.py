"""T047 (constitution II, FR-002, FR-003): tenant A never sees tenant B health data. B's brand id
is BRAND_NOT_FOUND, B's rule and channel filters return nothing of B, and no response of A
contains B ids, names, rules or channels."""

from __future__ import annotations

import pytest

from app.brand.repository import brand_id_for
from tests.conftest import TENANT_A, TENANT_B
from tests.health.doubles import assert_tenant_scoped
from tests.health.env import PERIOD, get, health_env

B_MARKERS = ("r-B1", "ca-B1", "BRV-01", "SAF-01", "Batik Bravo", TENANT_B, "aar-B1", "gv-B1")
PATHS = (
    "/api/v1/brand-health",
    "/api/v1/brand-health/engines",
    "/api/v1/brand-health/rules",
    "/api/v1/brand-health/rules/PROD-01/occurrences",
    "/api/v1/brand-health/safety/events",
    "/api/v1/brand-health/export?format=pdf",
)


@pytest.fixture
async def henv():
    env, sources = await health_env()
    yield env, sources
    await env.services.runs.shutdown()


@pytest.mark.parametrize("path", PATHS)
async def test_foreign_brand_is_not_found(henv, path):
    env, sources = henv
    async with env.client_for(TENANT_A) as client:
        res = await get(client, path, {**PERIOD, "brandId": brand_id_for(TENANT_B)})
    assert res.status_code == 404 and res.json()["error"]["code"] == "BRAND_NOT_FOUND"
    assert_tenant_scoped(sources, TENANT_A)


async def test_foreign_rule_and_channel_return_nothing_of_b(henv):
    env, sources = henv
    async with env.client_for(TENANT_A) as client:
        rule = await client.get("/api/v1/brand-health/rules/BRV-01/occurrences", params=PERIOD)
        channel = await client.get(
            "/api/v1/brand-health", params={**PERIOD, "channelId": "tiktokshop_main"}
        )
        rules = await client.get(
            "/api/v1/brand-health/rules", params={**PERIOD, "channelId": "tiktokshop_main"}
        )
        engines = await client.get(
            "/api/v1/brand-health/engines", params={**PERIOD, "channelId": "tiktokshop_main"}
        )
    assert rule.status_code == 404 and rule.json()["error"]["code"] == "RULE_NOT_FOUND"
    assert channel.status_code == 200
    runs = next(m for m in channel.json()["summary"] if m["metricId"] == "runs")
    assert runs["value"] == 0
    assert rules.json()["items"] == [] and engines.json()["items"] == []
    assert_tenant_scoped(sources, TENANT_A)


@pytest.mark.parametrize(
    "path",
    [
        *PATHS,
        "/api/v1/brand-health/options",
        "/api/v1/brand-health/card",
        "/api/v1/brand-health/eval",
    ],
)
async def test_responses_contain_no_foreign_data(henv, path):
    env, _ = henv
    params = {} if any(k in path for k in ("options", "card", "eval")) else PERIOD
    async with env.client_for(TENANT_A) as client:
        res = await get(client, path, params)
    assert res.status_code == 200, res.text
    for marker in B_MARKERS:
        assert marker not in res.text, (path, marker)
    assert '"tenantId"' not in res.text
    if "export" not in path:  # the export file name carries the tenant display name slug
        assert TENANT_A not in res.text


async def test_options_list_only_own_brand(henv):
    env, _ = henv
    async with env.client_for(TENANT_A) as client:
        body = (await client.get("/api/v1/brand-health/options")).json()
    assert [b["id"] for b in body["brands"]] == [brand_id_for(TENANT_A)]
    assert {c["id"] for c in body["channels"]} == {"ig_feed_4x5", "shopee_main", "tokopedia_main"}
