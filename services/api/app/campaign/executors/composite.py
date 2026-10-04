"""Composite executor (T033, FR-034 to FR-036): every rendered candidate gets the original cutout
pasted back in code (over the product the engine painted when it painted one, else at the shot
spec placement; feathered edge, eroded core equal to the cutout, model shadow kept or a code
contact shadow for generate-only scenes, capped edge color match); the candidate is stored under
the tenant's `assets/.../runs/<runId>/candidates/` and announced with `candidate.ready`."""

from __future__ import annotations

from agent_framework import Executor, WorkflowContext, handler

from app.campaign.events import ProgressEvent
from app.campaign.executors.common import composite_and_store, guard, step
from app.campaign.executors.state import CampaignState, CompositesDone, ImagesDone, StepFailed


async def run_composite(state: CampaignState, wctx: WorkflowContext) -> None:
    await step(wctx, state, "composite", "started", loop=0)
    for gen in state.generated:
        if state.stopped():
            return
        candidate = await composite_and_store(state, wctx, gen)
        if candidate is not None:
            state.drafts.append(candidate.id)
    if not state.drafts:
        raise StepFailed("NO_CANDIDATES", reason="no_candidates")
    await step(wctx, state, "composite", "completed", params={"count": len(state.drafts)}, loop=0)


class CompositeExecutor(Executor):
    def __init__(self, state: CampaignState) -> None:
        super().__init__(id="composite")
        self.state = state

    @handler
    async def run(
        self, msg: ImagesDone, ctx: WorkflowContext[CompositesDone, ProgressEvent]
    ) -> None:
        state = self.state
        await guard(state, "composite", run_composite(state, ctx), jagarupa__stage="draft")
        if not state.stopped():
            await ctx.send_message(CompositesDone(count=len(state.drafts)))
