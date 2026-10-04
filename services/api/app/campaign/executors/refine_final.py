"""Refine-final executor (T035, FR-042, FR-033, FR-045).

Loop 0: the picked draft is rendered again at the profile's final quality (`final` stage, never
`high`), with the picked draft as the edit base (and its product placement protected by the mask)
plus the product canvas and style references; the result is composited back from the original
cutout again and announced as `candidate.ready` stage `final`. Refine loops (Guardian
`regenerate`) render the Art Director's new spec at refine quality with the previous candidate as
an extra reference. Deleted references are not reused (T049). A final render that fails or is
blocked falls back to the best candidate so far (the loop never works around a filter).
"""

from __future__ import annotations

from agent_framework import Executor, WorkflowContext, handler

from app.campaign import shot_spec
from app.campaign.events import CampaignEmitter, ProgressEvent
from app.campaign.executors.common import (
    blocked_candidate,
    composite_and_store,
    guard,
    image_size,
    new_candidate_id,
    out,
    render,
    step,
    to_png,
)
from app.campaign.executors.image import build_op, count_filter_loop, gen_size, placement, target
from app.campaign.executors.references import live_references
from app.campaign.executors.state import CampaignState, FinalReady, Generated, Picked, SpecsReady
from app.campaign.models import Candidate, ReferenceItem


def _base_box(
    base: Candidate, stored: bytes, size: tuple[int, int]
) -> tuple[int, int, int, int] | None:
    """The picked draft's product box (where composite-back really pasted it) at `size`."""
    if base.composite is None:
        return None
    bw, bh = image_size(stored)
    if bw <= 0 or bh <= 0:
        return None
    x, y, w, h = base.composite.box
    sx, sy = size[0] / bw, size[1] / bh
    return round(x * sx), round(y * sy), max(1, round(w * sx)), max(1, round(h * sy))


async def run_final(state: CampaignState, wctx: WorkflowContext, loop: int, stage: str) -> None:
    await step(wctx, state, "refine_final", "started", loop=loop)
    if loop == 0:
        await out(wctx, state, CampaignEmitter.progress_event("refine"))
    base = state.candidates.get(state.current_id or "")
    if loop > 0:
        await live_references(state)
    spec = state.specs[0] if loop > 0 and state.specs else None
    if spec is None and base is not None and base.shotSpec is not None:
        spec = base.shotSpec.model_dump(mode="json", by_alias=True, exclude_none=True)
    if spec is None or base is None or base.workingRef is None:
        await step(wctx, state, "refine_final", "skipped", loop=loop, reason_code="no_spec")
        return
    size = gen_size(target(state))
    stored = await state.deps.storage.read(state.ctx, base.workingRef)
    base_png = to_png(stored, size)
    if loop == 0:
        op, path, items = build_op(
            state, spec, "final", base_image=base_png, base_box=_base_box(base, stored, size)
        )
    else:
        op, path, items = build_op(state, spec, "refine", extra_refs=[("previous", base_png)])
        items = [*items, ReferenceItem(assetId=base.id, role="previous_candidate")]
    outcome = await render(state, op)
    await count_filter_loop(state, wctx, outcome)
    candidate_id = new_candidate_id()
    gen = Generated(
        candidate_id=candidate_id,
        index=base.index,
        loop=min(loop, 2),
        stage=stage,
        spec=spec,
        prompt_hash=shot_spec.prompt_hash(op.prompt),
        path=path,
        references=items,
        generation_id=outcome.result.generation_id if outcome.result else None,
        working_ref=outcome.result.working_ref if outcome.result else None,
        safety=outcome.result.safety.action if outcome.result else "blocked",
        data=outcome.data,
        box_scale=placement(spec),
    )
    if outcome.data is None:
        if outcome.blocked:
            await blocked_candidate(state, gen)
        reason = "content_filter" if outcome.blocked else (outcome.code or "image_failed").lower()
        await step(wctx, state, "refine_final", "failed", loop=loop, reason_code=reason)
        return
    candidate = await composite_and_store(state, wctx, gen)
    if candidate is None:
        return
    candidate.status = "final"
    state.candidates[candidate.id] = candidate
    state.current_id = candidate.id
    await step(wctx, state, "refine_final", "completed", loop=loop)


class RefineFinalExecutor(Executor):
    def __init__(self, state: CampaignState) -> None:
        super().__init__(id="refine_final")
        self.state = state

    async def _finish(self, ctx: WorkflowContext, loop: int, rendered: bool) -> None:
        state = self.state
        if state.stopped():
            return
        await ctx.send_message(
            FinalReady(
                candidate_id=state.current_id,
                loop=state.loops_used,
                cap=state.loop_cap,
                skip=not rendered and loop > 0,
            )
        )

    @handler
    async def final(self, msg: Picked, ctx: WorkflowContext[FinalReady, ProgressEvent]) -> None:
        state = self.state
        before = state.current_id
        await guard(state, "refine_final", run_final(state, ctx, 0, "final"), jagarupa__loop=0)
        await self._finish(ctx, 0, state.current_id != before)

    @handler
    async def refine(
        self, msg: SpecsReady, ctx: WorkflowContext[FinalReady, ProgressEvent]
    ) -> None:
        state = self.state
        before = state.current_id
        await guard(
            state,
            "refine_final",
            run_final(state, ctx, msg.loop, "refine"),
            jagarupa__loop=msg.loop,
        )
        await self._finish(ctx, msg.loop, state.current_id != before)
