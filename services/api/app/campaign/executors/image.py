"""Image executor (T032, T046, T054, FR-030 to FR-033).

Draft stage: N candidates through `ImageService.render` only (never a provider), at the profile's
draft quality, paced by the 005 limiter, within the draft-stage deadline (3 minutes; the contact
sheet shows what is ready when at least one candidate exists). The path adapts to the served
engine (FR-031): `edit_mask` (product canvas on neutral grey, mask protecting the product,
references after it; the prompt reserves the masked product area and forbids a second product),
`edit_refs` (references only, cutout first) or `generate` (scene with reserved product and text
zones; the product is placed in code and gets a code contact shadow). Engines do not reliably
honor the mask (gpt-image-2 repaints the whole frame), so composite-back locates any product the
engine painted and replaces it with the real one (`composite.place_product`).
A content-filter block gets one sanitized retry inside 005, counted as a loop; a second block ends
that candidate as blocked. No candidates left: `NO_CANDIDATES` (or the 005 image code).
"""

from __future__ import annotations

import asyncio
from typing import Any

from agent_framework import Executor, WorkflowContext, handler

from app.campaign import plan, shot_spec
from app.campaign.composite import build_canvas, placement_box
from app.campaign.events import CampaignEmitter, ProgressEvent
from app.campaign.executors.common import (
    RenderOutcome,
    blocked_candidate,
    guard,
    new_candidate_id,
    out,
    render,
    step,
)
from app.campaign.executors.state import (
    CampaignState,
    Generated,
    ImagesDone,
    SpecsReady,
    StepFailed,
)
from app.campaign.models import ReferenceItem
from app.images.capabilities import ImageOp, ImageReference, RenderTarget

# Draft renders in flight per run (research: concurrency 3); the 005 limiter paces the engine.
DRAFT_CONCURRENCY = 3
GENERATE_ZONES = " Leave the {zone} area calm for text added later."
# Library style photos often show the product too; the engine must not copy it from them.
STYLE_REFS_NOTE = (
    " Images after the first are references for light, palette, surfaces and grain only: do not "
    "copy any product, package, text or person from them."
)
_PRODUCT_MODE = {"edit_mask": "masked", "edit_refs": "reference", "generate": "empty"}


def target(state: CampaignState) -> RenderTarget:
    masters = plan.masters_for(state.brief.channels)
    pack = masters[0]
    gen = pack.gen_request
    return RenderTarget(
        ratio=pack.ratio,
        width=pack.export[0],
        height=pack.export[1],
        gen_width=gen[0] if gen else None,
        gen_height=gen[1] if gen else None,
    )


def gen_size(t: RenderTarget) -> tuple[int, int]:
    return (t.gen_width or t.width, t.gen_height or t.height)


def placement(spec: dict[str, Any]) -> tuple[str, float]:
    subject = spec.get("subject") or {}
    return subject.get("placement") or "center", float(subject.get("scale") or 0.45)


def choose_path(state: CampaignState) -> str:
    deps = state.deps
    assert deps.images is not None and state.run.image is not None
    caps = deps.images.capabilities(state.run.image["servedEngine"])
    if caps.edit and caps.mask and state.cutout is not None:
        return "edit_mask"
    if caps.edit and caps.max_reference_images > 0 and state.cutout is not None:
        return "edit_refs"
    return "generate"


def build_op(
    state: CampaignState,
    spec: dict[str, Any],
    stage: str,
    *,
    base_image: bytes | None = None,
    base_box: tuple[int, int, int, int] | None = None,
    extra_refs: list[tuple[str, bytes]] | None = None,
) -> tuple[ImageOp, str, list[ReferenceItem]]:
    """ImageOp for one candidate; returns (op, path, references in send order). `base_box` is
    where the product sits in `base_image` (the picked draft's composite box) so the mask
    protects the real product there instead of at the planned placement."""
    t = target(state)
    path = choose_path(state)
    prompt = shot_spec.render_prompt(spec, _PRODUCT_MODE[path])
    size = gen_size(t)
    where, scale = placement(spec)
    refs: list[ImageReference] = []
    items: list[ReferenceItem] = []
    mask = None
    if path == "generate":
        zone = (spec.get("negativeSpace") or {}).get("zone", "top_30").replace("_", " ")
        prompt += GENERATE_ZONES.format(zone=zone)
        items = [r for r in state.references if r.role == "product_cutout"]
    else:
        assert state.cutout is not None
        if path == "edit_mask":
            box = (
                base_box
                if base_image is not None and base_box is not None
                else placement_box(size, where, scale, state.cutout_wh)
            )
            canvas, mask = build_canvas(state.cutout, size, box)
            first = base_image or canvas
        else:
            first = base_image or state.cutout
        refs.append(ImageReference(role="product_cutout", data=first, mime="image/png"))
        items = [r for r in state.references if r.role == "product_cutout"]
        for _role, data in extra_refs or []:
            refs.append(ImageReference(role="scene", data=data, mime="image/png"))
        for item in state.references:
            data = state.style_refs.get(item.assetId)
            if item.role in ("style", "store") and data is not None:
                refs.append(
                    ImageReference(
                        role="style" if item.role == "style" else "scene",
                        data=data,
                        mime="image/jpeg",
                    )
                )
                items.append(item)
        if len(refs) > 1:
            prompt += STYLE_REFS_NOTE
    op = ImageOp(
        stage=stage,  # type: ignore[arg-type]
        operation="generate" if path == "generate" else "edit",
        prompt=prompt,
        target=t,
        references=refs,
        mask=mask,
        mask_optional=True,
    )
    return op, path, items


async def count_filter_loop(
    state: CampaignState, wctx: WorkflowContext, outcome: RenderOutcome
) -> None:
    """FR-033, FR-045: a sanitized content-filter retry counts as a loop."""
    if outcome.retried and state.loops_used < state.loop_cap:
        state.loops_used += 1
        await out(
            wctx,
            state,
            CampaignEmitter.loop_iteration_event(
                state.loops_used, state.loop_cap, "content_filter_retry"
            ),
        )


async def render_drafts(state: CampaignState, wctx: WorkflowContext) -> None:
    await out(wctx, state, CampaignEmitter.progress_event("draft_stage"))
    specs = state.specs

    async def one(index: int, spec: dict[str, Any]) -> None:
        if state.stopped():
            return
        candidate_id = new_candidate_id()
        op, path, items = build_op(state, spec, "draft")
        await step(wctx, state, "image", "started", loop=0, candidate_index=index)
        outcome = await render(state, op)
        await count_filter_loop(state, wctx, outcome)
        gen = Generated(
            candidate_id=candidate_id,
            index=index,
            loop=0,
            stage="draft",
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
        if outcome.blocked:
            state.blocked += 1
            await blocked_candidate(state, gen)
            await step(
                wctx,
                state,
                "image",
                "failed",
                loop=0,
                candidate_index=index,
                reason_code="content_filter",
            )
            return
        if outcome.data is None:
            if outcome.code != "cancelled":
                state.failed += 1
                state.image_failure_code = outcome.code
                await step(
                    wctx,
                    state,
                    "image",
                    "failed",
                    loop=0,
                    candidate_index=index,
                    reason_code=(outcome.code or "image_failed").lower(),
                )
            return
        state.generated.append(gen)
        await step(wctx, state, "image", "completed", loop=0, candidate_index=index)

    slots = asyncio.Semaphore(DRAFT_CONCURRENCY)

    async def bounded(index: int, spec: dict[str, Any]) -> None:
        async with slots:
            await one(index, spec)

    tasks = [asyncio.create_task(bounded(i, s)) for i, s in enumerate(specs)]
    started = state.deps.clock()
    deadline = float(state.profile.draft_deadline_s)
    pending = set(tasks)
    try:
        while pending:
            done, pending = await asyncio.wait(pending, timeout=0.2)
            for task in done:
                task.result()
            elapsed = state.deps.clock() - started
            if state.stop is not None or (elapsed >= deadline and state.generated):
                break
    finally:
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
    if state.stopped():
        return
    state.generated.sort(key=lambda g: g.index)
    if not state.generated:
        code = (
            "NO_CANDIDATES"
            if state.blocked or not state.image_failure_code
            else (state.image_failure_code)
        )
        raise StepFailed(code, reason="no_candidates")


class ImageExecutor(Executor):
    def __init__(self, state: CampaignState) -> None:
        super().__init__(id="image")
        self.state = state

    @handler
    async def run(self, msg: SpecsReady, ctx: WorkflowContext[ImagesDone, ProgressEvent]) -> None:
        state = self.state
        await guard(state, "image", render_drafts(state, ctx), jagarupa__stage="draft")
        if not state.stopped():
            await ctx.send_message(ImagesDone(count=len(state.generated)))
