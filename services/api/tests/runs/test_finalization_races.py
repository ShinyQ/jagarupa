"""Regressions from code review: exactly one settlement and one terminal event per run, even when
the terminal write fails or a cancel races with completion; interrupted provisioning is repaired."""

from __future__ import annotations

import asyncio

import pytest

from app.tenancy.models import Membership, Tenant
from tests.conftest import TENANT_A, parse_sse, wait_terminal

SELF_TEST = {"kind": "self_test", "input": {"durationSeconds": 5, "intervalSeconds": 1}}


def _entries(env, run_id):
    return sorted(e["entryType"] for e in env.ledger.entries[TENANT_A] if e["runId"] == run_id)


async def test_failed_terminal_write_does_not_refund_a_settled_run(env):
    original = env.runs.update
    failures = {"n": 0}

    async def flaky_update(ctx, run):
        if run.state == "succeeded" and failures["n"] == 0:
            failures["n"] += 1
            raise RuntimeError("transient 503")
        await original(ctx, run)

    env.runs.update = flaky_update
    async with env.client_for() as client:
        run_id = (await client.post("/api/v1/runs", json=SELF_TEST)).json()["runId"]
        doc = await wait_terminal(env, TENANT_A, run_id)
        assert doc["state"] == "succeeded"
        events = parse_sse((await client.get(f"/api/v1/runs/{run_id}/events")).text)
        assert [e["type"] for e in events].count("run.succeeded") == 1
        assert not any(e["type"] == "run.failed" for e in events)
        assert (await client.get("/api/v1/credits")).json()["available"] == 19
    assert _entries(env, run_id) == ["reserve", "settle"]


async def test_cancel_racing_with_completion_is_rejected_without_refund(env):
    async with env.client_for() as client:
        run_id = (await client.post("/api/v1/runs", json=SELF_TEST)).json()["runId"]
        original_get = env.runs.get

        async def slow_get(ctx, rid):
            stale = await original_get(ctx, rid)
            await wait_terminal(env, TENANT_A, rid)
            await asyncio.sleep(0.01)
            return stale

        env.runs.get = slow_get
        res = await client.post(f"/api/v1/runs/{run_id}/cancel")
        env.runs.get = original_get
        assert res.status_code == 409
        events = parse_sse((await client.get(f"/api/v1/runs/{run_id}/events")).text)
        assert [e["type"] for e in events][-1] == "run.succeeded"
        assert not any(e["type"] == "run.cancelled" for e in events)
        assert (await client.get("/api/v1/credits")).json()["available"] == 19
    assert _entries(env, run_id) == ["reserve", "settle"]


async def test_interrupted_provisioning_is_repaired_on_next_sign_in(env):
    body = {
        "provider": "entra",
        "issuer": "https://login.microsoftonline.com/tid/v2.0",
        "subject": "crash",
        "email": "sari@example.com",
        "emailVerified": True,
        "displayName": "Sari",
    }
    original = env.tenants.system_create_tenant

    async def crash_after_tenant(tenant: Tenant, membership: Membership) -> bool:
        env.tenants.tenants[tenant.tenant_id] = tenant.to_doc()
        raise RuntimeError("crashed before membership")

    env.tenants.system_create_tenant = crash_after_tenant
    async with env.client_for(tenant_id=None, user_id="u-pending") as client:
        with pytest.raises(RuntimeError):
            await client.post("/api/v1/identity/resolve", json=body)
        env.tenants.system_create_tenant = original
        again = (await client.post("/api/v1/identity/resolve", json=body)).json()
    tenant_id = again["activeTenantId"]
    assert tenant_id and tenant_id.startswith("t-u-")
    grants = [e for e in env.ledger.entries[tenant_id] if e["entryType"] == "grant"]
    assert len(grants) == 1
