"""016 T022: tenant owners, demo sessions and non-allowlisted users get EVAL_FORBIDDEN on every
operator route (`/api/v1/ops/*`) and an `eval.access_refused` audit entry in `_platform`."""

from __future__ import annotations

import pytest

from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID
from tests.conftest import TENANT_A, USER_A, USER_B, build_env, make_settings

OPS = {"X-JR-Platform-Ops": "1"}
ROUTES = [
    ("GET", "/api/v1/ops/eval/overview", None),
    ("GET", "/api/v1/ops/eval/runs", None),
    ("POST", "/api/v1/ops/eval/runs", {"suite": "must_refuse"}),
    ("GET", "/api/v1/ops/eval/runs/20261005-0200-full-abc123", None),
    ("POST", "/api/v1/ops/eval/runs/20261005-0200-full-abc123/cancel", None),
    ("GET", "/api/v1/ops/eval/runs/20261005-0200-full-abc123/results", None),
    (
        "POST",
        "/api/v1/ops/eval/results/eres-20261005-0200-full-abc123-GB-01-x/labels",
        {"pass": True},
    ),
    ("PUT", "/api/v1/ops/eval/schedule", {"paused": True}),
]


@pytest.fixture
async def ops_env():
    env = await build_env(make_settings(platform_ops_allowlist=USER_B))
    yield env
    await env.services.runs.shutdown()


@pytest.mark.parametrize(("method", "path", "body"), ROUTES)
async def test_non_operators_are_refused_and_audited(ops_env, method, path, body):
    callers = [
        ops_env.client_for(TENANT_A, USER_A, extra=OPS),  # tenant owner, not allowlisted
        ops_env.client_for(DEMO_TENANT_ID, DEMO_USER_ID, demo=True, extra=OPS),  # demo session
        ops_env.client_for(None, USER_B),  # allowlisted user without the signed ops flag
    ]
    for client in callers:
        async with client:
            res = await client.request(method, path, json=body)
        assert res.status_code == 403, (path, res.text)
        assert res.json()["error"]["code"] == "EVAL_FORBIDDEN"
    refused = [e for e in ops_env.audit.entries if e["action"] == "eval.access_refused"]
    assert len(refused) == 3
    assert {e["tenantId"] for e in refused} == {"_platform"}
    assert {e["after"]["reason"] for e in refused} == {"allowlist", "demo", "flag"}


async def test_operator_passes_the_guard(ops_env):
    async with ops_env.client_for(None, USER_B, extra=OPS) as client:
        res = await client.get("/api/v1/ops/eval/overview")
    # The guard passed; the eval stores are not wired in this env.
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "EVAL_DATASET_NOT_RUNNABLE"
