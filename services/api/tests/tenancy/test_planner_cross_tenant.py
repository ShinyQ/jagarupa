"""T025 and T070 (FR-049): planner tenancy. Every tenant operation keys by the session tenant;
plans, items and custom moments of another tenant are not found; the dispatcher admits items only
in the plan owner's tenant."""

from __future__ import annotations

import inspect
from datetime import timedelta

import pytest

from app.planner.repository import CosmosPlannerRepository, PlannerRepository
from tests.planner.conftest import TENANT_A, TENANT_B, PlannerEnv, build_planner_env


@pytest.fixture
async def penv():
    env = await build_planner_env()
    yield env
    await env.planner.stop()
    await env.cenv.env.services.runs.shutdown()


@pytest.mark.parametrize("cls", [PlannerRepository, CosmosPlannerRepository])
def test_tenant_methods_take_context_first(cls):
    for name, fn in inspect.getmembers(cls, inspect.isfunction):
        if name.startswith("_") or name.startswith("system_"):
            continue
        params = list(inspect.signature(fn).parameters.values())
        assert params[1].name == "ctx", name
        assert params[1].annotation in ("TenantContext",), name


def test_tenant_queries_use_the_context_partition():
    for name, fn in inspect.getmembers(CosmosPlannerRepository, inspect.isfunction):
        source = inspect.getsource(fn)
        if name.startswith("system_") or "query_items(" not in source:
            continue
        assert "ctx.tenant_id" in source and "partition_key=" in source, name


async def test_foreign_plan_ids_are_not_found(penv: PlannerEnv):
    plan = await penv.create(TENANT_A)
    pid, iid = plan["planId"], plan["items"][0]["itemId"]
    headers = {"If-Match": plan["etag"]}
    penv.repo.calls.clear()
    async with penv.client(TENANT_B) as client:
        calls = [
            client.get(f"/api/v1/planner/plans/{pid}"),
            client.patch(f"/api/v1/planner/plans/{pid}", json={"name": "x"}, headers=headers),
            client.delete(f"/api/v1/planner/plans/{pid}", headers=headers),
            client.post(f"/api/v1/planner/plans/{pid}/estimate"),
            client.post(f"/api/v1/planner/plans/{pid}/precheck", headers=headers),
            client.post(
                f"/api/v1/planner/plans/{pid}/confirm",
                json={"estimateKey": "0" * 32},
                headers=headers,
            ),
            client.post(f"/api/v1/planner/plans/{pid}/cancel", headers=headers),
            client.post(f"/api/v1/planner/plans/{pid}/items/{iid}/start-now", headers=headers),
            client.post(f"/api/v1/planner/plans/{pid}/items/{iid}/cancel", headers=headers),
            client.post(
                f"/api/v1/planner/plans/{pid}/items/{iid}/retry",
                json={"estimateKey": "0" * 32},
                headers=headers,
            ),
            client.get(f"/api/v1/planner/plans/{pid}/series-check"),
        ]
        for call in calls:
            res = await call
            assert res.status_code == 404, res.text
            assert res.json()["error"]["code"] == "PLAN_NOT_FOUND"
        listed = (await client.get("/api/v1/planner/plans")).json()
        assert listed["items"] == []
    assert {t for _, t in penv.repo.calls} == {TENANT_B}
    assert penv.doc(TENANT_A, pid)["name"] == plan["name"]


async def test_foreign_products_brand_and_custom_moments(penv: PlannerEnv):
    day = (penv.today() + timedelta(days=30)).isoformat()
    async with penv.client(TENANT_A) as client:
        cm = (
            await client.post("/api/v1/planner/custom-moments", json={"name": "Bazar", "date": day})
        ).json()
    async with penv.client(TENANT_B) as client:
        res = await client.put(
            f"/api/v1/planner/custom-moments/{cm['customMomentId']}",
            json={"name": "x", "date": day},
        )
        assert res.status_code == 404
        assert res.json()["error"]["code"] == "CUSTOM_MOMENT_NOT_FOUND"
        res = await client.delete(f"/api/v1/planner/custom-moments/{cm['customMomentId']}")
        assert res.status_code == 404
        assert (await client.get("/api/v1/planner/custom-moments")).json()["items"] == []
        body = {
            "brandId": await penv.brand_id(TENANT_B),
            "period": {"startMonth": day[:7], "months": 1},
            "occurrenceIds": [f"{cm['customMomentId']}:{day}"],
            "productSkuClusterIds": [penv.cenv.products[TENANT_B]["sku"]],
            "channels": ["ig_feed_4x5"],
        }
        res = await client.post("/api/v1/planner/plans", json=body)
        assert res.status_code == 404
        body["occurrenceIds"] = [penv.payday()]
        body["period"] = {"startMonth": penv.payday()[7:14], "months": 1}
        body["productSkuClusterIds"] = [penv.cenv.products[TENANT_A]["sku"]]
        res = await client.post("/api/v1/planner/plans", json=body)
        assert res.status_code == 404
        body["productSkuClusterIds"] = [penv.cenv.products[TENANT_B]["sku"]]
        body["brandId"] = await penv.brand_id(TENANT_A)
        res = await client.post("/api/v1/planner/plans", json=body)
        assert res.status_code == 404


async def test_calendar_coverage_is_per_tenant(penv: PlannerEnv):
    plan = await penv.confirm(await penv.create(TENANT_A), TENANT_A)
    month = plan["items"][0]["occurrenceDate"][:7]
    async with penv.client(TENANT_A) as client:
        mine = (await client.get("/api/v1/planner/calendar", params={"from": month})).json()
    async with penv.client(TENANT_B) as client:
        theirs = (await client.get("/api/v1/planner/calendar", params={"from": month})).json()
    occ = plan["items"][0]["occurrenceId"]
    assert next(o for o in mine["occurrences"] if o["occurrenceId"] == occ)["coveredByPlan"]
    assert not next(o for o in theirs["occurrences"] if o["occurrenceId"] == occ)["coveredByPlan"]


async def test_dispatcher_admits_in_the_owner_tenant_only(penv: PlannerEnv):
    plan = await penv.confirm(await penv.create(TENANT_A), TENANT_A)
    penv.repo.plans[(TENANT_A, plan["planId"])][0]["items"][0]["startMode"] = "now"
    assert await penv.planner.dispatcher.tick() == 1
    run_id = penv.doc(TENANT_A, plan["planId"])["items"][0]["latestRunId"]
    assert (TENANT_A, run_id) in penv.cenv.env.runs.runs
    assert (TENANT_B, run_id) not in penv.cenv.env.runs.runs
    run = penv.cenv.env.runs.runs[(TENANT_A, run_id)]
    assert run["requestedBy"] == "u-alpha"


async def test_http_runs_cannot_claim_plan_linkage(penv: PlannerEnv):
    plan = await penv.create(TENANT_A)
    brief = dict(plan["items"][0]["brief"])
    brief["plan"] = {"planId": plan["planId"]}
    async with penv.client(TENANT_A) as client:
        res = await client.post("/api/v1/runs", json={"kind": "campaign", "input": brief})
    assert res.status_code == 422


async def test_reminders_stay_in_their_tenant(penv: PlannerEnv):
    from app.planner import ports

    created: list[tuple[str, dict]] = []

    class Recorder:
        async def create_if_absent(self, ctx, notification_id, kind, *, params, **refs):
            created.append((ctx.tenant_id, {"id": notification_id, **refs, **params}))
            return True

    ports.register("notifications", Recorder())
    day = (penv.today() + timedelta(days=5)).isoformat()
    async with penv.client(TENANT_A) as client:
        await client.post("/api/v1/planner/custom-moments", json={"name": "Bazar A", "date": day})
    plan = await penv.confirm(await penv.create(TENANT_A), TENANT_A)
    await penv.planner.reminders.run(force=True)
    assert created
    assert {t for t, _ in created} <= {TENANT_A, TENANT_B}
    for tenant, note in created:
        if tenant == TENANT_B:
            assert note.get("plan_id") != plan["planId"]
            assert "cm-" not in str(note)
    ids_a = {n["id"] for t, n in created if t == TENANT_A}
    ids_b = {n["id"] for t, n in created if t == TENANT_B}
    assert not ids_a & ids_b
