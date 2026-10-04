"""Review fixes: image ops settled on task cancellation, final gate `not_evaluated` is never a
pass, quota waits pause the active clock, G3 fails closed without a shield, failed runs settle
the credits of completed operations (safety blocks refund in full)."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from app.campaign import hooks
from app.campaign.executors import common, save
from app.campaign.executors.state import CampaignState
from app.campaign.hooks.base import ComposeResult
from app.campaign.models import GuardianVerdict
from app.guardrails.tool_output import ToolOutputGuard
from tests.campaign.conftest import (
    TENANT_A,
    run_events,
    start_campaign,
    validate_result,
    wait_gate,
)
from tests.campaign.doubles import JumpClock
from tests.conftest import wait_terminal

RUN_ID = "r-01JAGARUPARUN0000RF"


def ledger(cenv, run_id: str) -> list[tuple[str, int]]:
    return [
        (e["entryType"], e["amount"])
        for e in cenv.env.ledger.entries.get(TENANT_A, [])
        if e.get("runId") == run_id
    ]


class FakeImages:
    """ImageService stand-in: accrues one op, then waits (quota) or blocks until cancelled."""

    def __init__(self, clock: JumpClock | None = None, wait_s: float = 0.0) -> None:
        self.clock = clock
        self.wait_s = wait_s
        self.release = asyncio.Event()

    async def render(self, ctx, rr, op):
        rr.used_credits += 2
        rr.used_usd += 0.01
        rr.operations += 1
        if self.clock is not None:
            await rr.emit("status.waiting_quota", {"position": 1, "resource": "gpt-image-2"})
            self.clock.offset += self.wait_s
            await rr.emit("image.partial", {})
        await self.release.wait()
        raise AssertionError("not reached")


def fake_state(images, clock=None, emitted=None) -> CampaignState:
    async def emit(t, d):
        if emitted is not None:
            emitted.append(t)

    deps = SimpleNamespace(
        images=images,
        clock=clock or JumpClock(),
        runs=SimpleNamespace(platform=SimpleNamespace(price=lambda k: 0)),
    )
    run = SimpleNamespace(
        run_id=RUN_ID,
        ctx=SimpleNamespace(tenant_id=TENANT_A),
        emit=emit,
        cancelled=lambda: False,
        image={"servedEngine": "gpt-image-2"},
        reserved=10,
        campaign={},
    )
    state = CampaignState(deps=deps, run=run, brief=None, profile=None)  # type: ignore[arg-type]
    state.started_at = deps.clock()
    return state


async def test_cancelled_render_is_still_accounted():
    state = fake_state(FakeImages())
    task = asyncio.create_task(common.render(state, SimpleNamespace()))
    await asyncio.sleep(0.01)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    assert state.operations == 1 and state.used_credits == 2


async def test_quota_wait_pauses_active_clock():
    clock = JumpClock()
    emitted: list[str] = []
    images = FakeImages(clock, wait_s=300)
    state = fake_state(images, clock, emitted)
    task = asyncio.create_task(common.render(state, SimpleNamespace()))
    await asyncio.sleep(0.01)
    assert emitted == ["status.waiting_quota", "image.partial"]
    assert state.active_seconds() < 5
    assert not state.pauses
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)


def test_final_gate_not_evaluated_is_not_a_pass():
    state = fake_state(FakeImages())
    state.generative = True
    state.chosen_id = "cand-01JAGARUPACAND00001"
    state.outcome_hint = "passed"
    assert save.outcome(state) == "passed"  # final gate skipped: nothing composed
    state.final_verdict = GuardianVerdict(
        schemaVersion=1, verdict="not_evaluated", judge="none", findings=[]
    )
    assert save.outcome(state) == "needs_review"
    state.final_verdict = GuardianVerdict(
        schemaVersion=1, verdict="pass", judge="final", findings=[]
    )
    assert save.outcome(state) == "passed"


async def test_composed_with_default_final_gate_needs_review(campaign_env):
    class Pass:
        async def evaluate(self, ctx, candidate, sb, brand, stage, loop):
            return GuardianVerdict(schemaVersion=1, verdict="pass", judge="first_pass", findings=[])

    class Composer:
        async def compose(self, ctx, candidate, copy, brand, channels, post_fixes):
            return ComposeResult(composition="done", asset_ids=["a-01JAGARUPAASSET00001"])

    hooks.register("guardian", Pass())
    hooks.register("composer", Composer())
    run_id = await start_campaign(campaign_env)
    gate = await wait_gate(campaign_env, run_id)
    gate.submit(gate.candidate_ids[0], "u-alpha")
    run = await wait_terminal(campaign_env.env, TENANT_A, run_id, timeout=30)
    result = run_events(campaign_env, run_id)[-1]["data"]["result"]
    validate_result(result)
    assert run["state"] == "succeeded" and result["outcome"] == "needs_review"


async def test_final_gate_links_each_composed_asset_to_its_latest_final_verdict(campaign_env):
    """2026-10-04: nothing wrote `finalVerdictRef`, so the save step refused every composed asset
    (saved 0, failed 2) and the campaign library read score 0. A stale ref from an earlier
    attempt is replaced by the latest final verdict."""
    cenv = campaign_env
    ctx = cenv.ctx(TENANT_A)
    asset_id = "ca-01JAGARUPAASSET00001"

    class Pass:
        async def evaluate(self, ctx, candidate, sb, brand, stage, loop):
            return GuardianVerdict(schemaVersion=1, verdict="pass", judge="first_pass", findings=[])

    class Composer:
        async def compose(self, ctx, candidate, copy, brand, channels, post_fixes):
            await cenv.repo.put_doc(
                ctx,
                {
                    "id": asset_id,
                    "type": "composed_asset",
                    "runId": candidate.runId,
                    "status": "composed",
                    "finalVerdictRef": f"gv-{candidate.runId}-{asset_id}-final-1",
                },
            )
            return ComposeResult(composition="done", asset_ids=[asset_id])

    class FinalGate:
        async def evaluate(self, ctx, composed, brand):
            run_id = (await cenv.repo.get_doc(ctx, asset_id, "composed_asset"))["runId"]
            for attempt in (1, 2):
                await cenv.repo.put_doc(
                    ctx,
                    {
                        "id": f"gv-{run_id}-{asset_id}-final-{attempt}",
                        "type": "guardian_verdict",
                        "runId": run_id,
                        "stage": "final",
                        "subjectId": asset_id,
                        "attempt": attempt,
                    },
                )
            return GuardianVerdict(schemaVersion=1, verdict="pass", judge="final", findings=[])

    hooks.register("guardian", Pass())
    hooks.register("composer", Composer())
    hooks.register("final_gate", FinalGate())
    run_id = await start_campaign(cenv)
    gate = await wait_gate(cenv, run_id)
    gate.submit(gate.candidate_ids[0], "u-alpha")
    await wait_terminal(cenv.env, TENANT_A, run_id, timeout=30)
    doc = await cenv.repo.get_doc(ctx, asset_id, "composed_asset")
    assert doc["finalVerdictRef"] == f"gv-{run_id}-{asset_id}-final-2"


async def test_g3_without_shield_fails_closed():
    emitted: list[tuple[str, dict]] = []

    async def emit(t, d):
        emitted.append((t, d))

    ctx = SimpleNamespace(tenant_id=TENANT_A)
    docs = [{"source": "library:la-1", "text": "Foto toko"}]
    assert await ToolOutputGuard(None, None).screen_documents(ctx, RUN_ID, docs, emit) == []
    assert emitted[0][1]["reasonCode"] == "g3_unavailable_dropped"
    guard = ToolOutputGuard(None, None, allow_unscreened=True)
    assert await guard.screen_documents(ctx, RUN_ID, docs) == docs


async def test_failure_after_renders_settles_used_credits(campaign_env, monkeypatch):
    """The 4 drafts were rendered, then the run fails with a code: their image credits are
    settled and only the rest is refunded."""
    from app.campaign.executors import composite
    from app.campaign.executors.state import StepFailed

    async def fail_composite(state, wctx):
        raise StepFailed("NO_CANDIDATES", reason="no_candidates")

    monkeypatch.setattr(composite, "run_composite", fail_composite)
    cenv = campaign_env
    run_id = await start_campaign(cenv)
    run = await wait_terminal(cenv.env, TENANT_A, run_id, timeout=30)
    assert run["state"] == "failed" and run["outcome"]["code"] == "NO_CANDIDATES"
    entries = ledger(cenv, run_id)
    settled = [amount for kind, amount in entries if kind == "settle"]
    assert settled and settled[0] == run["credits"]["actual"] > 0
    assert "refund" not in [k for k, _ in entries]
    terminal = run_events(cenv, run_id)[-1]["data"]["credits"]
    assert terminal["refunded"] == run["credits"]["reserved"] - run["credits"]["actual"]


async def test_safety_block_refunds_in_full(campaign_env, monkeypatch):
    from app.campaign.executors import composite
    from app.campaign.executors.state import StepFailed

    async def blocked(state, wctx):
        raise StepFailed("NO_CANDIDATES", reason="image_output_blocked", state="blocked")

    monkeypatch.setattr(composite, "run_composite", blocked)
    run_id = await start_campaign(campaign_env)
    run = await wait_terminal(campaign_env.env, TENANT_A, run_id, timeout=30)
    assert run["state"] == "blocked"
    kinds = [k for k, _ in ledger(campaign_env, run_id)]
    assert "refund" in kinds and "settle" not in kinds
    assert run["credits"]["actual"] == 0
