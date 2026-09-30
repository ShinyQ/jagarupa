"""T022 (constitution II): every health query issued for a tenant request carries the session
tenant as hierarchical partition prefix and `@t` value (recording Cosmos double); the only
exemptions are the platform eval read (`_platform`) and the operator tenant enumeration."""

from __future__ import annotations

import pytest

from tests.conftest import TENANT_A, TENANT_B, USER_B
from tests.health.doubles import assert_tenant_scoped
from tests.health.env import PERIOD, get, health_env

TENANT_PATHS = (
    "/api/v1/brand-health",
    "/api/v1/brand-health/options",
    "/api/v1/brand-health/engines",
    "/api/v1/brand-health/rules",
    "/api/v1/brand-health/rules/PROD-01/occurrences",
    "/api/v1/brand-health/card",
    "/api/v1/brand-health/eval",
    "/api/v1/brand-health/export?format=csv",
)


@pytest.fixture
async def henv():
    env, sources = await health_env()
    yield env, sources
    await env.services.runs.shutdown()


@pytest.mark.parametrize("path", TENANT_PATHS)
@pytest.mark.parametrize(("tenant", "user"), [(TENANT_A, "u-alpha"), (TENANT_B, USER_B)])
async def test_every_query_carries_the_session_prefix(henv, path, tenant, user):
    env, sources = henv
    params = {} if "card" in path or "eval" in path or "options" in path else PERIOD
    async with env.client_for(tenant, user) as client:
        res = await get(client, path, params)
    assert res.status_code in (200, 404), res.text
    if "eval" in path:
        assert all(pk == "_platform" for _, c in sources.calls() for pk in [c["partition_key"]])
        return
    assert_tenant_scoped(sources, tenant)
