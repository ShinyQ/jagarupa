"""Brand kit workflow (T018, research R1): one Microsoft Agent Framework graph per run.

`prepare` -> fan-out `logo_clean` (code), `palette` (code), `photo_analyst` (Luna) -> fan-in
`kit_synthesizer` (Luna) -> `kit_validator` (code) -> `render` (code). Executors yield `RunEventOut`
intermediate outputs that `run_kit` maps onto 001 run events: `run.progress` steps `brandkit.*`,
`brandkit.section_ready` per finished kit card section and `guardrail.blocked` (G5). A failure is
recorded on the state and the downstream executors pass through, so the run ends with one code.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Never

from agent_framework import Executor, WorkflowBuilder, WorkflowContext, handler

from app.brand import brands
from app.brand.models import BrandKitRunData
from app.brand.pipeline import (
    kit_synthesizer,
    kit_validator,
    logo_clean,
    palette_step,
    photo_analyst,
    prepare,
    render,
)
from app.brand.pipeline.state import KitFailure, KitState, RunEventOut, progress
from app.brand.ports import BrandDeps
from app.brand.storage import draft_prefix
from app.brand.telemetry import brandkit_span, record_model
from app.runs.kinds.base import ExecutionContext, KindResult, RunCancelled, RunFailed

logger = logging.getLogger(__name__)
LOGO_WAIT_SECONDS = 45.0


@dataclass
class KitStart:
    run_id: str


@dataclass
class StepDone:
    step: str


@dataclass
class KitSummary:
    ok: bool


async def _guard(state: KitState, name: str, coro) -> list[RunEventOut]:
    if state.stopped():
        coro.close()
        return []
    try:
        with brandkit_span(name, state.ctx, run_id=state.run_id):
            return list(await coro or [])
    except KitFailure as exc:
        state.failure = state.failure or exc
    except Exception:  # noqa: BLE001 - mapped to one terminal failure code
        logger.exception("brand kit step %s failed", name)
        state.failure = state.failure or KitFailure(
            "BRANDKIT_VALIDATION_FAILED" if name in ("validate", "render") else "INTERNAL_ERROR"
        )
    return []


class PrepareExecutor(Executor):
    def __init__(self, state: KitState) -> None:
        super().__init__(id="prepare")
        self.state = state

    @handler
    async def run(self, msg: KitStart, ctx: WorkflowContext[StepDone, RunEventOut]) -> None:
        state = self.state
        await ctx.yield_output(progress("prepare", 2))

        async def work():
            await prepare.load_inputs(state)
            await prepare.open_draft(state)

        await _guard(state, "prepare", work())
        await ctx.send_message(StepDone("prepare"))


class LogoExecutor(Executor):
    def __init__(self, state: KitState) -> None:
        super().__init__(id="logo_clean")
        self.state = state

    @handler
    async def run(self, msg: StepDone, ctx: WorkflowContext[StepDone, RunEventOut]) -> None:
        try:
            if not self.state.stopped():
                await ctx.yield_output(progress("logo", 10))
            for event in await _guard(self.state, "logo", logo_clean.run(self.state)):
                await ctx.yield_output(event)
        finally:
            self.state.logo_done.set()
        await ctx.send_message(StepDone("logo"))


class PaletteExecutor(Executor):
    def __init__(self, state: KitState) -> None:
        super().__init__(id="palette")
        self.state = state

    @handler
    async def run(self, msg: StepDone, ctx: WorkflowContext[StepDone, RunEventOut]) -> None:
        if not self.state.stopped():
            await ctx.yield_output(progress("palette", 15))
        # The palette weights the cleaned logo foreground: wait briefly for the logo step.
        try:
            await asyncio.wait_for(self.state.logo_done.wait(), timeout=LOGO_WAIT_SECONDS)
        except TimeoutError:
            logger.warning("palette started without the cleaned logo")
        await _guard(self.state, "palette", palette_step.run(self.state))
        await ctx.send_message(StepDone("palette"))


class AnalystExecutor(Executor):
    def __init__(self, state: KitState) -> None:
        super().__init__(id="photo_analyst")
        self.state = state

    @handler
    async def run(self, msg: StepDone, ctx: WorkflowContext[StepDone, RunEventOut]) -> None:
        if not self.state.stopped():
            await ctx.yield_output(progress("photos", 20))
        for event in await _guard(self.state, "photos", photo_analyst.run(self.state)):
            await ctx.yield_output(event)
        await ctx.send_message(StepDone("photos"))


class SynthesizerExecutor(Executor):
    def __init__(self, state: KitState) -> None:
        super().__init__(id="kit_synthesizer")
        self.state = state

    @handler
    async def run(self, msgs: list[StepDone], ctx: WorkflowContext[StepDone, RunEventOut]) -> None:
        state = self.state
        if not state.stopped():
            await ctx.yield_output(progress("synthesize", 45))
        await _guard(state, "synthesize", kit_synthesizer.run(state))
        await ctx.send_message(StepDone("synthesize"))


class ValidatorExecutor(Executor):
    def __init__(self, state: KitState) -> None:
        super().__init__(id="kit_validator")
        self.state = state

    @handler
    async def run(self, msg: StepDone, ctx: WorkflowContext[StepDone, RunEventOut]) -> None:
        if not self.state.stopped():
            await ctx.yield_output(progress("validate", 80))
        for event in await _guard(self.state, "validate", kit_validator.run(self.state)):
            await ctx.yield_output(event)
        await ctx.send_message(StepDone("validate"))


class RenderExecutor(Executor):
    def __init__(self, state: KitState) -> None:
        super().__init__(id="render")
        self.state = state

    @handler
    async def run(
        self, msg: StepDone, ctx: WorkflowContext[Never, KitSummary | RunEventOut]
    ) -> None:
        if not self.state.stopped():
            await ctx.yield_output(progress("render", 90))
        for event in await _guard(self.state, "render", render.run(self.state)):
            await ctx.yield_output(event)
        await ctx.yield_output(KitSummary(ok=not self.state.stopped()))


def build_workflow(state: KitState):
    prep = PrepareExecutor(state)
    branches = [LogoExecutor(state), PaletteExecutor(state), AnalystExecutor(state)]
    synth = SynthesizerExecutor(state)
    validate = ValidatorExecutor(state)
    final = RenderExecutor(state)
    return (
        WorkflowBuilder(
            start_executor=prep,
            name="brand_kit",
            description="JagaRupa auto brand kit (feature 004)",
            output_from=[final],
            intermediate_output_from="all_other",
        )
        .add_fan_out_edges(prep, branches)
        .add_fan_in_edges(branches, synth)
        .add_edge(synth, validate)
        .add_edge(validate, final)
        .build()
    )


async def _cleanup_failed(state: KitState) -> None:
    """A failed or cancelled run leaves no partial draft and no active run pointer."""
    deps, ctx = state.deps, state.ctx
    draft_id = state.draft.id if state.draft else None

    def clear(brand) -> None:
        if brand.activeKitRunId == state.run_id:
            brand.activeKitRunId = None
        if draft_id and brand.draftId == draft_id:
            brand.draftId = None

    try:
        await brands.update(deps, ctx, clear)
        if draft_id:
            await deps.repo.delete_draft(ctx, draft_id)
            await deps.blobs.delete_prefix(ctx, draft_prefix(state.brand_id, draft_id))
    except Exception:  # noqa: BLE001 - the reconciler finishes the cleanup
        logger.exception("brand kit cleanup after run %s failed", state.run_id)


async def run_kit(deps: BrandDeps, run: ExecutionContext, data: BrandKitRunData) -> KindResult:
    ctx = run.ctx
    brand, _ = await brands.get_or_create(deps, ctx)
    state = KitState(
        deps=deps,
        ctx=ctx,
        run_id=run.run_id,
        data=data,
        brand_id=brand.id,
        business_name=(data.businessName or brand.name or ctx.tenant.display_name)[:80],
        cancelled=run.cancelled,
    )
    succeeded = False
    try:
        workflow = build_workflow(state)
        with brandkit_span("run", ctx, run_id=run.run_id) as current:
            async for event in workflow.run(KitStart(run_id=run.run_id), stream=True):
                if event.type == "intermediate" and isinstance(event.data, RunEventOut):
                    await run.emit(event.data.type, event.data.data)
            record_model(current, None, state.usage)
        if run.cancelled():
            raise RunCancelled(0)
        if state.failure is not None:
            failure = state.failure
            raise RunFailed(
                failure.code,
                reason="category_prohibited" if failure.blocked else "kit_failed",
                state="blocked" if failure.blocked else "failed",
            )
        assert state.draft is not None
        await run.emit("run.progress", progress("render", 100).data)

        def done(b) -> None:
            if b.activeKitRunId == state.run_id:
                b.activeKitRunId = None

        await brands.update(deps, ctx, done)
        succeeded = True
    finally:
        if not succeeded:
            await _cleanup_failed(state)
    return KindResult(
        actual_credits=0,
        result={"brandId": state.brand_id, "draftId": state.draft.id},
        reason="draft_ready",
    )
