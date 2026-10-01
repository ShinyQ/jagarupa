"""T074 (FR-005): operator operations refuse non-allowlisted users, demo sessions, tenant owners,
the header without the allowlist and the allowlist without the header; every refusal is audited
as `health.ops_refused` in `_platform`; an allowlisted operator with the header succeeds."""

from __future__ import annotations

import pytest

from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID
from tests.conftest import TENANT_A
from tests.health.env import OPS_USER, PERIOD, get, health_env

OPS_PATHS = (
    "/api/v1/ops/brand-health",
    "/api/v1/ops/brand-health/tenants",
    "/api/v1/ops/brand-health/export?format=csv",
)
FLAG = {"X-JR-Platform-Ops": "1"}


@pytest.fixture
async def henv():
    env, sources = await health_env(platform_ops_allowlist=f"{OPS_USER},{DEMO_USER_ID}")
    yield env, sources
    await env.services.runs.shutdown()


CASES = [
    ("non_allowlisted", dict(tenant_id=None, user_id="u-random", extra=FLAG), "not_allowlisted"),
    ("tenant_owner", dict(tenant_id=TENANT_A, user_id="u-alpha", extra=FLAG), "not_allowlisted"),
    (
        "demo",
        dict(tenant_id=DEMO_TENANT_ID, user_id=DEMO_USER_ID, demo=True, extra=FLAG),
        "demo_session",
    ),
    ("allowlist_without_header", dict(tenant_id=None, user_id=OPS_USER), "missing_flag"),
    (
        "wrong_header",
        dict(tenant_id=None, user_id=OPS_USER, extra={"X-JR-Platform-Ops": "0"}),
        "missing_flag",
    ),
]


@pytest.mark.parametrize("path", OPS_PATHS)
@pytest.mark.parametrize(("name", "kwargs", "reason"), CASES, ids=[c[0] for c in CASES])
async def test_refused_and_audited(henv, path, name, kwargs, reason):
    env, sources = henv
    async with env.client_for(**kwargs) as client:
        res = await get(client, path, PERIOD)
    assert res.status_code == 403, name
    assert res.json()["error"]["code"] == "OPS_FORBIDDEN"
    refused = [e for e in env.audit.entries if e["action"] == "health.ops_refused"]
    assert len(refused) == 1 and refused[0]["tenantId"] == "_platform"
    assert refused[0]["after"] == {"reason": reason}
    assert sources.calls() == []  # nothing was read


async def test_unauthenticated_caller_refused(henv):
    env, _ = henv
    async with env.client_for(None, OPS_USER, token=None, extra=FLAG) as client:
        res = await client.get("/api/v1/ops/brand-health")
    assert res.status_code == 401


@pytest.mark.parametrize("path", OPS_PATHS)
async def test_allowlisted_operator_succeeds(henv, path):
    env, _ = henv
    async with env.client_for(None, OPS_USER, extra=FLAG) as client:
        res = await get(client, path, PERIOD)
    assert res.status_code == 200, res.text
    assert not [e for e in env.audit.entries if e["action"] == "health.ops_refused"]
