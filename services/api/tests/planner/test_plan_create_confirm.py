"""T041 (US2): create, estimate, pre-check and confirm a plan without generating."""

from __future__ import annotations

import pytest

from tests.planner.conftest import TENANT_A, PlannerEnv

pytestmark = pytest.mark.asyncio


async def test_create_estimate_confirm_creates_no_run_and_no_reservation(penv: PlannerEnv):
    plan = await penv.create()
    assert plan["state"] == "draft"
    item = plan["items"][0]
    assert item["state"] == "draft"
    assert item["brief"]["candidateCount"] == 1
    assert item["brief"]["occasion"] == "payday"
    assert item["brief"]["presetId"] == plan["seriesLook"]["presetId"]

    async with penv.client() as client:
        est = (await client.post(f"/api/v1/planner/plans/{plan['planId']}/estimate")).json()
    assert est["itemCount"] == 1
    assert est["maxCredits"] == est["items"][0]["maxCredits"] > 0
    assert est["coveredCount"] == 1

    runs_before = len(penv.cenv.env.runs.runs)
    entries_before = sum(len(v) for v in penv.cenv.env.ledger.entries.values())
    active = await penv.confirm(plan)
    assert active["state"] == "active"
    assert active["items"][0]["state"] == "scheduled"
    assert active["items"][0]["estimate"]["maxCredits"] == est["maxCredits"]
    assert len(penv.cenv.env.runs.runs) == runs_before
    assert sum(len(v) for v in penv.cenv.env.ledger.entries.values()) == entries_before
    actions = [a["action"] for a in penv.cenv.env.audit.entries]
    assert "plan.confirmed" in actions


async def test_confirm_with_stale_estimate_key_refused(penv: PlannerEnv):
    plan = await penv.create()
    async with penv.client() as client:
        res = await client.post(
            f"/api/v1/planner/plans/{plan['planId']}/confirm",
            json={"estimateKey": "0" * 32},
            headers={"If-Match": plan["etag"]},
        )
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "PLAN_ESTIMATE_STALE"


async def test_stale_etag_is_412(penv: PlannerEnv):
    plan = await penv.create()
    async with penv.client() as client:
        res = await client.patch(
            f"/api/v1/planner/plans/{plan['planId']}",
            json={"name": "Promo gajian"},
            headers={"If-Match": '"old"'},
        )
    assert res.status_code == 412
    assert res.json()["error"]["code"] == "PLAN_STALE"


async def test_limits_and_unset_moment(penv: PlannerEnv):
    today = penv.today()
    # A configured moment in a year without a date cannot be planned.
    async with penv.client() as client:
        res = await client.post(
            "/api/v1/planner/plans",
            json={
                "brandId": await penv.brand_id(),
                "period": {"startMonth": f"{today.year + 5}-01", "months": 1},
                "occurrenceIds": [f"imlek:{today.year + 5}-01-01"],
                "productSkuClusterIds": [penv.cenv.products[TENANT_A]["sku"]],
                "channels": ["ig_feed_4x5"],
            },
        )
    assert res.status_code == 422
    assert res.json()["error"]["code"] in ("MOMENT_DATE_UNSET", "MOMENT_OUT_OF_PERIOD")


async def test_credit_coverage_blocks_confirm(penv: PlannerEnv):
    plan = await penv.create()
    ctx = penv.ctx()
    ledger = penv.cenv.env.services.ledger
    summary = await ledger.summary(ctx)
    # Spend the balance through a reservation of another run id.
    await ledger.reserve(ctx, "r-00000000000000000000000000", summary["available"])
    async with penv.client() as client:
        est = (await client.post(f"/api/v1/planner/plans/{plan['planId']}/estimate")).json()
        assert est["coveredCount"] == 0
        res = await client.post(
            f"/api/v1/planner/plans/{plan['planId']}/confirm",
            json={"estimateKey": est["estimateKey"]},
            headers={"If-Match": plan["etag"]},
        )
    assert res.status_code == 402
    assert res.json()["error"]["code"] == "PLAN_CREDITS_INSUFFICIENT"


async def test_delete_only_drafts(penv: PlannerEnv):
    plan = await penv.create()
    async with penv.client() as client:
        res = await client.delete(
            f"/api/v1/planner/plans/{plan['planId']}", headers={"If-Match": plan["etag"]}
        )
    assert res.status_code == 204
    assert not penv.repo.plans
