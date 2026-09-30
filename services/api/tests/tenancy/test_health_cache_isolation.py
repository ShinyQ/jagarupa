"""T048 (FR-004): identical queries from A then B within the TTL return each tenant's own values;
cache keys include the tenant id; a forced refresh of A never evicts B."""

from __future__ import annotations

import pytest

from app.health.cache import HealthCache, cache_key
from tests.conftest import TENANT_A, TENANT_B, USER_B
from tests.health.env import PERIOD, health_env


@pytest.fixture
async def henv():
    env, sources = await health_env()
    yield env, sources
    await env.services.runs.shutdown()


def _runs(body: dict) -> float:
    return next(m["value"] for m in body["summary"] if m["metricId"] == "runs")


async def test_identical_queries_stay_per_tenant(henv):
    env, _ = henv
    async with env.client_for(TENANT_A) as a:
        first_a = (await a.get("/api/v1/brand-health", params=PERIOD)).json()
    async with env.client_for(TENANT_B, USER_B) as b:
        first_b = (await b.get("/api/v1/brand-health", params=PERIOD)).json()
    assert _runs(first_a) == 5 and _runs(first_b) == 1
    assert first_b["cached"] is False
    async with env.client_for(TENANT_A) as a:
        again_a = (await a.get("/api/v1/brand-health", params=PERIOD)).json()
    assert again_a["cached"] is True and _runs(again_a) == 5


def test_keys_include_tenant():
    query = {"from": "2026-09-01", "to": "2026-09-30"}
    assert cache_key(TENANT_A, "overview", query, "health-1") != cache_key(
        TENANT_B, "overview", query, "health-1"
    )
    assert cache_key(TENANT_A, "overview", query, "health-1") != cache_key(
        TENANT_A, "overview", query, "health-2"
    )


async def test_forced_refresh_never_evicts_other_tenant():
    now = [0.0]
    cache = HealthCache(max_entries=8, refresh_min_seconds=30, clock=lambda: now[0])
    key_a = cache_key(TENANT_A, "overview", {}, "v")
    key_b = cache_key(TENANT_B, "overview", {}, "v")

    async def value(v):
        return v

    assert await cache.get_or_compute(key_a, 300, lambda: value("a1")) == ("a1", False)
    assert await cache.get_or_compute(key_b, 300, lambda: value("b1")) == ("b1", False)
    assert await cache.get_or_compute(key_a, 300, lambda: value("a2"), force=True) == ("a1", True)
    now[0] = 31
    assert await cache.get_or_compute(key_a, 300, lambda: value("a3"), force=True) == ("a3", False)
    assert await cache.get_or_compute(key_b, 300, lambda: value("b2")) == ("b1", True)
