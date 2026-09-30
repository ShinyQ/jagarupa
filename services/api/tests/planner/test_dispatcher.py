"""T048 (US3): dispatcher with a fake clock and the in-process repository double."""

from __future__ import annotations

import asyncio
from datetime import date

from app.runs.registry import ActiveRun
from tests.campaign.conftest import wait_for
from tests.planner.conftest import TENANT_A, TENANT_B, PlannerEnv


def _item(penv: PlannerEnv, plan: dict, tenant: str = TENANT_A) -> dict:
    return penv.doc(tenant, plan["planId"])["items"][0]


async def _open_window(penv: PlannerEnv, plan: dict, tenant: str = TENANT_A) -> None:
    start = date.fromisoformat(_item(penv, plan, tenant)["window"]["start"])
    penv.clock.set_local(start, 9)


async def _wait_item(penv: PlannerEnv, plan: dict, states: set[str], tenant: str = TENANT_A):
    return await wait_for(lambda: _item(penv, plan, tenant)["state"] in states)


async def test_item_admitted_when_window_opens_and_reaches_ready(penv: PlannerEnv):
    plan = await penv.confirm(await penv.create())
    dispatcher = penv.planner.dispatcher
    # Window not open yet: nothing admitted.
    assert await dispatcher.tick() == 0
    assert _item(penv, plan)["state"] == "scheduled"
    await _open_window(penv, plan)
    assert await dispatcher.tick() == 1
    item = _item(penv, plan)
    run_id = item["latestRunId"]
    run = penv.cenv.env.runs.runs[(TENANT_A, run_id)]
    assert run["campaign"]["plan"]["planId"] == plan["planId"]
    assert run["campaign"]["plan"]["origin"] == "plan"
    assert run["input"]["candidateCount"] == 1
    await _wait_item(penv, plan, {"ready", "needs_attention"})
    item = _item(penv, plan)
    assert item["state"] == "ready", item
    assert item["attempts"][0]["outcome"] == "succeeded"
    assert item["credits"]["settled"] > 0


async def test_claim_is_idempotent_under_double_tick(penv: PlannerEnv):
    plan = await penv.confirm(await penv.create())
    await _open_window(penv, plan)
    dispatcher = penv.planner.dispatcher
    results = await asyncio.gather(dispatcher.tick(), dispatcher.tick())
    assert sum(results) == 1
    await _wait_item(penv, plan, {"ready", "needs_attention"})
    assert len(_item(penv, plan)["attempts"]) == 1


async def test_idle_rule_and_global_cap(penv: PlannerEnv):
    a = await penv.confirm(await penv.create(TENANT_A), TENANT_A)
    b = await penv.confirm(await penv.create(TENANT_B), TENANT_B)
    await _open_window(penv, a)
    registry = penv.cenv.env.services.runs.registry
    # Tenant A has an interactive run: its plan item waits; B is admitted (global cap 1).
    fake = ActiveRun(
        run_id="r-busyAAAAAAAAAAAA",
        tenant_id=TENANT_A,
        kind="campaign",
        ctx=None,
        ticket=None,  # type: ignore[arg-type]
    )
    registry.add(fake)
    try:
        assert await penv.planner.dispatcher.tick() == 1
        assert _item(penv, a, TENANT_A)["state"] == "scheduled"
        assert _item(penv, b, TENANT_B)["state"] in ("queued", "running", "ready")
        # Global cap: while B's item is in flight nothing else starts.
        registry.remove("r-busyAAAAAAAAAAAA")
        if _item(penv, b, TENANT_B)["state"] in ("queued", "running"):
            assert await penv.planner.dispatcher.tick() == 0
    finally:
        registry.remove("r-busyAAAAAAAAAAAA")
    await _wait_item(penv, b, {"ready", "needs_attention"}, TENANT_B)


async def test_estimate_increase_blocks_admission(penv: PlannerEnv):
    plan = await penv.confirm(await penv.create())
    doc, etag = penv.repo.plans[(TENANT_A, plan["planId"])]
    doc["items"][0]["estimate"]["maxCredits"] = 1
    await _open_window(penv, plan)
    assert await penv.planner.dispatcher.tick() == 0
    item = _item(penv, plan)
    assert item["state"] == "needs_attention"
    assert item["attention"]["code"] == "PLAN_ESTIMATE_CHANGED"
    assert not item.get("latestRunId")


async def test_waiting_credits_then_missed(penv: PlannerEnv):
    plan = await penv.confirm(await penv.create())
    ctx = penv.ctx()
    ledger = penv.cenv.env.services.ledger
    available = (await ledger.summary(ctx))["available"]
    await ledger.reserve(ctx, "r-00000000000000000000000001", available)
    await _open_window(penv, plan)
    assert await penv.planner.dispatcher.tick() == 0
    assert _item(penv, plan)["state"] == "waiting_credits"
    latest = date.fromisoformat(_item(penv, plan)["window"]["latestStart"])
    penv.clock.set_local(date.fromordinal(latest.toordinal() + 1), 9)
    await penv.planner.dispatcher.tick()
    item = _item(penv, plan)
    assert item["state"] == "missed"
    assert item["attention"]["code"] == "WINDOW_MISSED"


async def test_retry_once_after_system_restart(penv: PlannerEnv):
    from app.planner import reconcile
    from app.runs.models import Run, RunCredits, RunOutcome

    plan = await penv.confirm(await penv.create())
    item_id = _item(penv, plan)["itemId"]
    run = Run(
        id="r-restartAAAAAAAAAA",
        tenantId=TENANT_A,
        kind="campaign",
        input={},
        requestedBy="u-alpha",
        state="failed",
        credits=RunCredits(estimated=1, reserved=1),
        outcome=RunOutcome(reason="system_restart", code="SYSTEM_RESTART"),
        campaign={"plan": {"planId": plan["planId"], "itemId": item_id, "attempt": 1}},
        createdAt="2026-10-01T00:00:00Z",
    )
    await reconcile.on_run_terminal(penv.planner.core, penv.ctx(), run)
    item = _item(penv, plan)
    assert item["state"] == "scheduled"
    assert item["retriesUsed"] == 1
    run2 = run.model_copy(update={"id": "r-restartBBBBBBBBBB"})
    # The dispatcher admitted the retry as attempt 2.
    stored = penv.repo.plans[(TENANT_A, plan["planId"])][0]["items"][0]
    stored.update({"state": "queued", "latestRunId": run2.id})
    await reconcile.on_run_terminal(penv.planner.core, penv.ctx(), run2)
    item = _item(penv, plan)
    assert item["state"] == "needs_attention"
    assert item["attention"]["code"] == "RUN_FAILED"


async def test_suspended_tenant_not_admitted(penv: PlannerEnv):
    plan = await penv.confirm(await penv.create())
    await _open_window(penv, plan)
    penv.cenv.env.tenants.tenants[TENANT_A]["status"] = "suspended"
    assert await penv.planner.dispatcher.tick() == 0
    item = _item(penv, plan)
    assert item["attention"]["code"] == "TENANT_SUSPENDED"
    assert not item.get("latestRunId")


async def test_calendar_drift_marks_removed_moment(penv: PlannerEnv):
    from dataclasses import replace

    from app.planner import reconcile

    plan = await penv.confirm(await penv.create())
    core = penv.planner.core
    original = core.calendar
    try:
        core.calendar = replace(
            original,
            version="2099.1.1",
            moments=tuple(m for m in original.moments if m.id != "payday"),
        )
        await reconcile.reconcile_plan(core, penv.ctx(), plan["planId"])
    finally:
        core.calendar = original
    doc = penv.doc(TENANT_A, plan["planId"])
    assert doc["calendarVersion"] == "2099.1.1"
    assert doc["items"][0]["attention"]["code"] == "MOMENT_REMOVED"
    assert any(n["code"] == "MOMENT_REMOVED" for n in doc["notices"])
