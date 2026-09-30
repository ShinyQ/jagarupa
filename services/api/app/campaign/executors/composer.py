"""Composer executor (T036, FR-056): calls the Composer hook (009) with the chosen candidate, the
copy pack, the brand context, the selected channels, the queued post fixes and a `ComposeRun`
(brief, shot spec, cutout, required disclaimers and directives, event writer). The default hook
returns no composed assets (`composition: pending`); a failing hook marks `composition` missing
and the run ends `partial` (FR-065)."""

from __future__ import annotations

import inspect
import logging

from agent_framework import Executor, WorkflowContext, handler

from app.campaign import hooks
from app.campaign.events import CampaignEmitter, ProgressEvent
from app.campaign.executors.common import out, step
from app.campaign.executors.state import CampaignState, Composed, CopyDone, Recompose
from app.campaign.hooks.base import ComposeResult, ComposeRun
from app.campaign.telemetry import campaign_span

logger = logging.getLogger(__name__)


def _accepts_run(fn) -> bool:
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False
    return "run" in params or any(p.kind is p.VAR_KEYWORD for p in params.values())


async def run_composer(
    state: CampaignState, wctx: WorkflowContext, recompose: bool = False
) -> None:
    await out(wctx, state, CampaignEmitter.progress_event("compose"))
    await step(wctx, state, "composer", "started")
    candidate = state.candidates.get(state.chosen_id or "")

    async def emit(event_type: str, data: dict) -> None:
        await out(wctx, state, ProgressEvent(event_type, data))

    run = ComposeRun(
        run_id=state.run_id,
        brief=state.brief,
        shot_spec=candidate.shotSpec if candidate is not None else None,
        cutout=state.cutout,
        product=dict(state.product),
        disclaimers=[d.model_dump() for d in (state.copy.disclaimers if state.copy else [])],
        directives=list(getattr(state, "directives", None) or []),
        emit=emit,
    )
    try:
        with campaign_span("composer", state.ctx, run_id=state.run_id, jagarupa__hook="composer"):
            composer = hooks.get("composer")
            previous = state.compose
            if recompose and previous is not None and hasattr(composer, "recompose"):
                # 007 `composer_recompose` (FR-046) through the 009 re-compose entry point:
                # the final gate's post findings, attempt 2, same catalog.
                result = await composer.recompose(
                    state.ctx,
                    candidate=candidate,
                    copy=state.copy,
                    brand=state.brand,
                    post_fixes=list(state.post_fixes),
                    composed_asset_ids=list(previous.asset_ids),
                    run=run,
                )
                if not result.asset_ids:
                    result = previous
            else:
                # `run` is an additive keyword (009); hooks written against the 006 protocol
                # keep working without it.
                extra = {"run": run} if _accepts_run(composer.compose) else {}
                result = await composer.compose(
                    state.ctx,
                    candidate,
                    state.copy,
                    state.brand,
                    list(state.brief.channels),
                    list(state.post_fixes),
                    **extra,
                )
    except Exception:  # noqa: BLE001 - FR-065 partial outcome
        logger.exception("composer hook failed for run %s", state.run_id)
        state.compose = ComposeResult(composition="failed")
        state.missing.append("composition")
        await step(wctx, state, "composer", "failed", reason_code="hook_failed")
        return
    state.compose = result
    if result.channels or result.catalog:
        # 009 additive run doc block: catalog snapshot, per-channel status and recompose count.
        state.campaign["composer"] = {
            **result.catalog,
            "recomposeCount": state.recompose_count,
            "channels": result.channels,
        }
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
        await self._compose(ctx)

    @handler
    async def recompose(
        self, msg: Recompose, ctx: WorkflowContext[Composed, ProgressEvent]
    ) -> None:
        """007 re-compose edge (FR-046): the final gate's post findings, once per run."""
        await self._compose(ctx, recompose=True)

    async def _compose(
        self, ctx: WorkflowContext[Composed, ProgressEvent], recompose: bool = False
    ) -> None:
        state = self.state
        if state.stopped():
            return
        await run_composer(state, ctx, recompose)
        if not state.stopped():
            composition = state.compose.composition if state.compose else "pending"
            await ctx.send_message(Composed(composition=composition))
