"""FR-018: membership removal or tenant suspension takes effect on the next request."""

from __future__ import annotations

from tests.conftest import TENANT_A, USER_A


async def test_removed_membership_refused_next_request(env):
    async with env.client_for() as client:
        assert (await client.get("/api/v1/me")).status_code == 200
        env.tenants.memberships[(TENANT_A, USER_A)]["status"] = "removed"
        res = await client.get("/api/v1/me")
        assert res.status_code == 403
        assert res.json()["error"]["code"] == "TENANT_FORBIDDEN"


async def test_suspended_tenant_refused(env):
    env.tenants.tenants[TENANT_A]["status"] = "suspended"
    async with env.client_for() as client:
        res = await client.post(
            "/api/v1/runs", json={"kind": "self_test", "input": {"durationSeconds": 5}}
        )
        assert res.status_code == 403
        assert res.json()["error"]["details"] == {"reason": "suspended"}
    assert env.runs.runs == {}
