"""Composer executor (T036, FR-056): calls the Composer hook (009) with the chosen candidate, the
copy pack, the brand context, the selected channels and the queued post fixes. The default hook
returns no composed assets (`composition: pending`); a failing hook marks `composition` missing
and the run ends `partial` (FR-065)."""

from __future__ import annotations

import logging

from agent_framework import Executor, WorkflowContext, handler

from app.campaign import hooks
from app.campaign.events import CampaignEmitter, ProgressEvent
from app.campaign.executors.common import out, step
from app.campaign.executors.state import CampaignState, Composed, CopyDone
from app.campaign.hooks.base import ComposeResult
from app.campaign.telemetry import campaign_span

logger = logging.getLogger(__name__)


async def run_composer(state: CampaignState, wctx: WorkflowContext) -> None:
    await out(wctx, state, CampaignEmitter.progress_event("compose"))
    await step(wctx, state, "composer", "started")
    candidate = state.candidates.get(state.chosen_id or "")
    try:
        with campaign_span("composer", state.ctx, run_id=state.run_id, jagarupa__hook="composer"):
            result = await hooks.get("composer").compose(
                state.ctx,
                candidate,
                state.copy,
                state.brand,
                list(state.brief.channels),
                list(state.post_fixes),
            )
    except Exception:  # noqa: BLE001 - FR-065 partial outcome
        logger.exception("composer hook failed for run %s", state.run_id)
        state.compose = ComposeResult(composition="failed")
        state.missing.append("composition")
        await step(wctx, state, "composer", "failed", reason_code="hook_failed")
        return
    state.compose = result
    status = "completed" if result.composition == "done" else "skipped"
    await step(
        wctx,
        state,
        "composer",
        status,
        params={"composition": result.composition, "assets": len(result.asset_ids)},
    )


class ComposerExecutor(Executor):
    def __init__(self, state: CampaignState) -> None:
        super().__init__(id="composer")
        self.state = state

    @handler
    async def run(self, msg: CopyDone, ctx: WorkflowContext[Composed, ProgressEvent]) -> None:
        state = self.state
        if state.stopped():
            return
        await run_composer(state, ctx)
        if not state.stopped():
            composition = state.compose.composition if state.compose else "pending"
            await ctx.send_message(Composed(composition=composition))
