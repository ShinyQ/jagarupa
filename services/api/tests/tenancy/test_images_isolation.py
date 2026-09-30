"""T022, T025, T043 (FR-010, FR-063): generations, links, usage, estimates and probe starts
are scoped to the session tenant; tenant ids in bodies or queries are rejected or ignored."""

from __future__ import annotations

import pytest

from tests.conftest import TENANT_A, TENANT_B, USER_B
from tests.doubles import ScriptedAdapter
from tests.images.probe_helpers import run_probe, start_probe


@pytest.fixture(autouse=True)
def _reset():
    ScriptedAdapter.scripts = {}
    ScriptedAdapter.calls = []


async def _b_generation(env) -> tuple[str, str]:
    async with env.client_for(TENANT_B, USER_B) as client:
        run_id, run = await run_probe(env, client, tenant=TENANT_B)
    assert run["state"] == "succeeded"
    gen = next(d for (t, _), d in env.services.images.generations.docs.items() if t == TENANT_B)
    return run_id, gen["id"]


async def test_tenant_cannot_read_other_tenant_generations_or_links(env):
    run_id, gen_id = await _b_generation(env)
    async with env.client_for() as client:
        assert (await client.get(f"/api/v1/runs/{run_id}/generations")).status_code == 404
        for variant in ("fit", "raw", "partial"):
            res = await client.get(f"/api/v1/generations/{gen_id}/link?variant={variant}")
            assert res.status_code == 404
    async with env.client_for(TENANT_B, USER_B) as client:
        items = (await client.get(f"/api/v1/runs/{run_id}/generations")).json()["items"]
        assert [i["generationId"] for i in items] == [gen_id]
        link = (await client.get(f"/api/v1/generations/{gen_id}/link")).json()
        assert TENANT_B in link["url"] and "fit.png" in link["url"]


async def test_usage_and_blobs_stay_in_tenant(env):
    await _b_generation(env)
    ctx_a = env.ctx(TENANT_A)
    assert all(e["tenantId"] == TENANT_B for e in env.services.images.usage.entries)
    assert await env.services.images.usage.list_for_run(ctx_a, "r-anything") == []
    assert all(blob.startswith(f"{TENANT_B}/") for _, blob in env.services.images.blobs.blobs)


async def test_estimate_and_probe_reject_tenant_ids(env):
    async with env.client_for() as client:
        plan = {"targets": [{"ratio": "1:1", "width": 1080, "height": 1080}]}
        res = await client.post(
            "/api/v1/image-engines/estimate", json={**plan, "tenantId": TENANT_B}
        )
        assert res.status_code == 422
        res = await client.post(f"/api/v1/image-engines/estimate?tenantId={TENANT_B}", json=plan)
        assert res.status_code == 200
        res = await start_probe(env, client, tenantId=TENANT_B)
        assert res.status_code == 422
        res = await client.get("/api/v1/image-engines", headers={"X-JR-Tenant-Id": TENANT_A})
        assert res.status_code == 200


async def test_engine_refusal_reserves_nothing(env):
    async with env.client_for() as client:
        res = await start_probe(env, client, engine="gpt-image-1.5")
        assert res.status_code == 422 and res.json()["error"]["details"]["reason"] == "not_offered"
    summary = await env.services.ledger.summary(env.ctx(TENANT_A))
    assert summary["reserved"] == 0 and summary["available"] == 20


async def test_demo_can_estimate_and_probe(env):
    from tests.conftest import demo_client

    async with demo_client(env) as demo:
        plan = {"targets": [{"ratio": "1:1", "width": 1080, "height": 1080}]}
        assert (await demo.post("/api/v1/image-engines/estimate", json=plan)).status_code == 200
        assert (await start_probe(env, demo)).status_code == 202
        res = await demo.patch("/api/v1/tenant/settings", json={"imageAutoFallback": False})
        assert res.status_code == 403
