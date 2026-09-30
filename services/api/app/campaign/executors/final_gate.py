"""Final gate executor (T036, FR-056): the final gate hook (007 final stage) evaluates composed
assets. Nothing composed (default Composer): the step is skipped and no verdict is invented. A
failing hook marks `final_gate` missing (partial, FR-065)."""

from __future__ import annotations

import logging

from agent_framework import Executor, WorkflowContext, handler
from pydantic import ValidationError

from app.campaign import hooks
from app.campaign.events import CampaignEmitter, ProgressEvent
from app.campaign.executors.common import out, step
from app.campaign.executors.state import CampaignState, Composed, FinalChecked
from app.campaign.models import GuardianVerdict
from app.campaign.telemetry import campaign_span

logger = logging.getLogger(__name__)


async def run_final_gate(state: CampaignState, wctx: WorkflowContext) -> None:
    composed = state.compose
    if composed is None or not composed.asset_ids:
        await step(wctx, state, "final_gate", "skipped", reason_code="nothing_composed")
        return
    await step(wctx, state, "final_gate", "started")
    try:
        with campaign_span(
            "final_gate", state.ctx, run_id=state.run_id, jagarupa__hook="final_gate"
        ):
            raw = await hooks.get("final_gate").evaluate(state.ctx, composed, state.brand)
        verdict = GuardianVerdict.model_validate(
            raw.model_dump(by_alias=True) if hasattr(raw, "model_dump") else raw
        )
    except (Exception, ValidationError):  # noqa: BLE001 - FR-065 partial outcome
        logger.exception("final gate hook failed for run %s", state.run_id)
        state.missing.append("final_gate")
        await step(wctx, state, "final_gate", "failed", reason_code="hook_failed")
        return
    state.final_verdict = verdict
    if state.chosen_id:
        for finding in verdict.findings:
            await out(
                wctx, state, CampaignEmitter.finding_event(state.chosen_id, "final", 0, finding)
            )
        await out(wctx, state, CampaignEmitter.verdict_event(state.chosen_id, "final", 0, verdict))
    await step(wctx, state, "final_gate", "completed", params={"verdict": verdict.verdict})


class FinalGateExecutor(Executor):
    def __init__(self, state: CampaignState) -> None:
        super().__init__(id="final_gate")
        self.state = state

    @handler
    async def run(self, msg: Composed, ctx: WorkflowContext[FinalChecked, ProgressEvent]) -> None:
        state = self.state
        if state.stopped():
            return
        await run_final_gate(state, ctx)
        if not state.stopped():
            await ctx.send_message(FinalChecked())
