"""FR-044, T046: tenant A cannot get status, stream, cancel or list tenant B runs; demo policy."""

from __future__ import annotations

from tests.conftest import TENANT_A, TENANT_B, USER_B, demo_client, wait_terminal

SELF_TEST = {"kind": "self_test", "input": {"durationSeconds": 5, "intervalSeconds": 1}}


async def test_cross_tenant_run_access_is_404(env):
    async with env.client_for(TENANT_B, USER_B) as b:
        run_b = (await b.post("/api/v1/runs", json=SELF_TEST)).json()["runId"]
    async with env.client_for() as a:
        run_a = (await a.post("/api/v1/runs", json=SELF_TEST)).json()["runId"]
        await wait_terminal(env, TENANT_A, run_a)
        await wait_terminal(env, TENANT_B, run_b)
        assert (await a.get(f"/api/v1/runs/{run_b}")).status_code == 404
        assert (await a.get(f"/api/v1/runs/{run_b}/events")).status_code == 404
        assert (await a.post(f"/api/v1/runs/{run_b}/cancel")).status_code == 404
        assert [r["runId"] for r in (await a.get("/api/v1/runs")).json()["items"]] == [run_a]


async def test_event_payloads_never_carry_tenant(env):
    async with env.client_for() as a:
        run_a = (await a.post("/api/v1/runs", json=SELF_TEST)).json()["runId"]
        await wait_terminal(env, TENANT_A, run_a)
        body = (await a.get(f"/api/v1/runs/{run_a}/events")).text
        assert TENANT_A not in body and "tenantId" not in body


async def test_demo_may_start_and_cancel_runs_but_not_change_settings(env):
    async with demo_client(env) as demo:
        res = await demo.post("/api/v1/runs", json=SELF_TEST)
        assert res.status_code == 202
        run_id = res.json()["runId"]
        cancel = await demo.post(f"/api/v1/runs/{run_id}/cancel")
        assert cancel.status_code in (202, 409)
        refused = await demo.patch("/api/v1/tenant/settings", json={"locale": "en"})
        assert refused.status_code == 403
        assert refused.json()["error"]["code"] == "DEMO_READ_ONLY"
        audited = await demo.post(
            "/api/v1/audit/demo-refusal", json={"method": "DELETE", "path": "/app/x"}
        )
        assert audited.status_code == 204
    actions = [(e["action"], e["tenantId"]) for e in env.audit.entries]
    assert actions.count(("demo.refused", "t-umkm-busari")) == 2


async def test_demo_refusal_endpoint_is_demo_only(env):
    async with env.client_for() as owner:
        res = await owner.post("/api/v1/audit/demo-refusal", json={"method": "POST", "path": "/x"})
        assert res.status_code == 403


async def test_demo_sessions_rejected_when_flag_off(env):
    env.services.settings.demo_login_enabled = False
    async with demo_client(env) as demo:
        res = await demo.get("/api/v1/me")
        assert res.status_code == 401
