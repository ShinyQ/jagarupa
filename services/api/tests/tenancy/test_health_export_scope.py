"""T049: export rows contain only the caller tenant's data and write exactly one
`health.exported` audit entry in the caller's partition."""

from __future__ import annotations

import pytest

from tests.conftest import TENANT_A, TENANT_B, USER_B
from tests.health.env import PERIOD, health_env


@pytest.fixture
async def henv():
    env, sources = await health_env()
    yield env, sources
    await env.services.runs.shutdown()


async def test_export_scoped_to_caller(henv):
    env, _ = henv
    async with env.client_for(TENANT_B, USER_B) as client:
        res = await client.get("/api/v1/brand-health/export", params={**PERIOD, "format": "csv"})
    assert res.status_code == 200
    text = res.text
    for marker in ("r-A1", "ca-A1", "PROD-01", "HAL-02", "SLP-C07", "Kopi Alpha", TENANT_A):
        assert marker not in text
    rules = next(s for s in res.json()["sheets"] if s["sheetName"] == "rules")
    assert {r["ruleId"] for r in rules["rows"]} == {"BRV-01", "SAF-01"}
    entries = [e for e in env.audit.entries if e["action"] == "health.exported"]
    assert [e["tenantId"] for e in entries] == [TENANT_B]
    assert entries[0]["actor"] == USER_B


async def test_demo_session_may_export(henv):
    env, _ = henv
    from tests.conftest import demo_client

    async with demo_client(env) as client:
        res = await client.get("/api/v1/brand-health/export", params={**PERIOD, "format": "pdf"})
    assert res.status_code == 200
