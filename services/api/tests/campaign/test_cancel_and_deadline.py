"""Cancellation and the active-time deadline (T059, T060, T062, FR-017, FR-063, FR-064).

- cancel while a model call is in flight in the draft stage: the run ends `cancelled` within the
  grace period, no image call starts, everything is refunded;
- cancel while waiting for the pick: ends at once, the 4 drafts are settled, the rest refunded,
  no further image call;
- deadline without a composited candidate: `RUN_DEADLINE_EXCEEDED`, full refund;
- deadline with composited candidates: succeeded, outcome `needs_review`;
- pick waiting time does not count toward the deadline.
"""

from __future__ import annotations

import asyncio

import pytest

from app.campaign import hooks, workflow
from app.campaign.models import GuardianVerdict
from tests.campaign.conftest import (
    TENANT_A,
    build_campaign_env,
    default_agents,
    run_events,
    start_campaign,
    validate_event,
    validate_result,
    wait_gate,
)
from tests.campaign.doubles import BlockingAgents, JumpClock
from tests.conftest import wait_terminal
from tests.doubles import ScriptedAdapter


@pytest.fixture(autouse=True)
def _short_grace(monkeypatch):
    monkeypatch.setattr(workflow, "CANCEL_GRACE_S", 0.3)


def entries(cenv, run_id: str) -> list[dict]:
    return [e for e in cenv.env.ledger.entries.get(TENANT_A, []) if e.get("runId") == run_id]


async def cancel(cenv, run_id: str) -> None:
    async with cenv.client() as client:
        res = await client.post(f"/api/v1/runs/{run_id}/cancel")
    assert res.status_code in (200, 202), res.text


async def blocking_env(role: str):
    agents = BlockingAgents(default_agents().responders, role)
    cenv = await build_campaign_env(agents=agents)
    return cenv, agents


async def test_cancel_during_draft_stage():
    cenv, agents = await blocking_env("art_director")
    try:
        run_id = await start_campaign(cenv)
        await asyncio.wait_for(agents.entered.wait(), 10)
        loop = asyncio.get_running_loop()
        started = loop.time()
        await cancel(cenv, run_id)
        run = await wait_terminal(cenv.env, TENANT_A, run_id, timeout=10)
        assert loop.time() - started < 5
        assert run["state"] == "cancelled"
        assert not ScriptedAdapter.calls
        kinds = [e["entryType"] for e in entries(cenv, run_id)]
        assert kinds.count("reserve") == 1
        assert run["credits"]["actual"] == 0
        for env in run_events(cenv, run_id):
            validate_event(env)
        assert run_events(cenv, run_id)[-1]["type"] == "run.cancelled"
    finally:
        agents.release.set()
        await cenv.env.services.runs.shutdown()


async def test_cancel_during_pick_wait(campaign_env):
    cenv = campaign_env
    run_id = await start_campaign(cenv)
    await wait_gate(cenv, run_id)
    calls = len(ScriptedAdapter.calls)
    assert calls == 4
    await cancel(cenv, run_id)
    run = await wait_terminal(cenv.env, TENANT_A, run_id, timeout=5)
    assert run["state"] == "cancelled"
    assert len(ScriptedAdapter.calls) == calls
    assert cenv.deps.pick_gates.get(TENANT_A, run_id) is None
    reserved = run["credits"]["reserved"]
    assert 0 < run["credits"]["actual"] < reserved
    terminal = run_events(cenv, run_id)[-1]
    assert terminal["type"] == "run.cancelled"
    assert terminal["data"]["credits"]["refunded"] == reserved - run["credits"]["actual"]
    assert run["campaign"]["outcome"] == "none"


async def test_deadline_without_candidate_fails():
    cenv, agents = await blocking_env("art_director")
    clock = JumpClock()
    cenv.deps.clock = clock
    try:
        run_id = await start_campaign(cenv)
        await asyncio.wait_for(agents.entered.wait(), 10)
        clock.offset += 601
        run = await wait_terminal(cenv.env, TENANT_A, run_id, timeout=10)
        assert run["state"] == "failed"
        assert run["outcome"]["code"] == "RUN_DEADLINE_EXCEEDED"
        assert run["credits"]["actual"] == 0
        assert not ScriptedAdapter.calls
    finally:
        agents.release.set()
        await cenv.env.services.runs.shutdown()


async def test_deadline_with_composited_candidate_is_needs_review(campaign_env):
    cenv = campaign_env
    clock = JumpClock()
    cenv.deps.clock = clock
    entered, release = asyncio.Event(), asyncio.Event()

    class SlowGuardian:
        async def evaluate(self, ctx, candidate, sb, brand, stage, loop):
            entered.set()
            await release.wait()
            return GuardianVerdict(schemaVersion=1, verdict="pass", judge="none", findings=[])

    hooks.register("guardian", SlowGuardian())
    run_id = await start_campaign(cenv)
    gate = await wait_gate(cenv, run_id)
    # Waiting for the pick is excluded from active time (FR-017).
    clock.offset += 900
    await asyncio.sleep(0.2)
    assert cenv.env.runs.runs[(TENANT_A, run_id)]["state"] == "running"
    gate.submit(gate.candidate_ids[0], "u-alpha")
    await asyncio.wait_for(entered.wait(), 10)
    clock.offset += 601
    try:
        run = await wait_terminal(cenv.env, TENANT_A, run_id, timeout=10)
    finally:
        release.set()
    assert run["state"] == "succeeded", run
    result = run_events(cenv, run_id)[-1]["data"]["result"]
    validate_result(result)
    assert result["outcome"] == "needs_review"
    assert result["candidateId"]
