"""Campaign workflow (T017, T018, T048, T059, T060, research R1, FR-013 to FR-017, FR-063 to
FR-066).

One Microsoft Agent Framework graph per run (never reused): `brief` > `brand_knowledge` >
`references` > `art_director` > `image` > `composite` > `pick` > `refine_final` > `guardian`, with
the mutually exclusive loop edges `needs_refine` (to `art_director`) and `finished` (to
`copywriter`), then `composer` > `final_gate` > `save`. Non-generative channel sets
(`real_photo_only`, `cutout_on_white`) route `references` straight to `copywriter` (no image, pick
or loop). `max_iterations=40` is the runaway guard, `output_from=[save]`,
`intermediate_output_from="all_other"`: executors yield frozen `ProgressEvent`s that `run_campaign`
appends in order through the 001 event writer.

`run_campaign` also owns the run-level controls: cancellation (no new model or image call after
the request, the in-flight step gets at most `CANCEL_GRACE_S`, the pick gate is released, completed
operations are settled), the active-time deadline (pick waits excluded; `needs_review` with a
composited candidate, else `RUN_DEADLINE_EXCEEDED`), coded failures and the terminal
`campaign-result.v1` result.
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

from agent_framework import WorkflowBuilder

from app.campaign import plan
from app.campaign.events import ProgressEvent
from app.campaign.executors.art_director import ArtDirectorExecutor
from app.campaign.executors.brand_knowledge import BrandKnowledgeExecutor
from app.campaign.executors.brief import BriefExecutor
from app.campaign.executors.common import actual_credits, image_actual
from app.campaign.executors.composer import ComposerExecutor
from app.campaign.executors.composite import CompositeExecutor
from app.campaign.executors.copywriter import CopywriterExecutor
from app.campaign.executors.final_gate import FinalGateExecutor
from app.campaign.executors.guardian import GuardianExecutor, best_candidate
from app.campaign.executors.image import ImageExecutor
from app.campaign.executors.pick import PickExecutor
from app.campaign.executors.references import ReferencesExecutor
from app.campaign.executors.refine_final import RefineFinalExecutor
from app.campaign.executors.save import SaveExecutor, audit_record, build_result
from app.campaign.executors.state import (
    CampaignStart,
    CampaignState,
    RefsDone,
    SpecsReady,
    finished,
    is_final_checked,
    is_recompose,
    needs_refine,
)
from app.campaign.profile import resolve_profile
from app.campaign.telemetry import campaign_span, enable_instrumentation, set_span_attrs
from app.runs.kinds.base import ExecutionContext, KindResult, RunCancelled, RunFailed

if TYPE_CHECKING:
    from app.campaign.admission import AdmissionPlan
    from app.campaign.deps import CampaignDeps
    from app.campaign.models import CampaignBrief

logger = logging.getLogger(__name__)

MAX_ITERATIONS = 40
WATCH_INTERVAL_S = 0.05
CANCEL_GRACE_S = 4.0
NODES: tuple[str, ...] = (
    "brief",
    "brand_knowledge",
    "references",
    "art_director",
    "image",
    "composite",
    "pick",
    "refine_final",
    "guardian",
    "copywriter",
    "composer",
    "final_gate",
    "save",
)


def is_generative(msg: RefsDone) -> bool:
    return msg.generative


def is_not_generative(msg: RefsDone) -> bool:
    return not msg.generative


def is_draft(msg: SpecsReady) -> bool:
    return msg.stage == "draft"


def is_refine(msg: SpecsReady) -> bool:
    return msg.stage != "draft"


def build_workflow(state: CampaignState, executors: dict[str, Any] | None = None):
    """New graph for one run. `executors` lets tests swap nodes (stub executors)."""
    nodes = {
        "brief": BriefExecutor,
        "brand_knowledge": BrandKnowledgeExecutor,
        "references": ReferencesExecutor,
        "art_director": ArtDirectorExecutor,
        "image": ImageExecutor,
        "composite": CompositeExecutor,
        "pick": PickExecutor,
        "refine_final": RefineFinalExecutor,
        "guardian": GuardianExecutor,
        "copywriter": CopywriterExecutor,
        "composer": ComposerExecutor,
        "final_gate": FinalGateExecutor,
        "save": SaveExecutor,
    }
    built = {name: (executors or {}).get(name, cls)(state) for name, cls in nodes.items()}
    e = built
    return (
        WorkflowBuilder(
            max_iterations=MAX_ITERATIONS,
            name="campaign",
            description="JagaRupa campaign engine (feature 006)",
            start_executor=e["brief"],
            output_from=[e["save"]],
            intermediate_output_from="all_other",
        )
        .add_edge(e["brief"], e["brand_knowledge"])
        .add_edge(e["brand_knowledge"], e["references"])
        .add_edge(e["references"], e["art_director"], condition=is_generative)
        .add_edge(e["references"], e["copywriter"], condition=is_not_generative)
        .add_edge(e["art_director"], e["image"], condition=is_draft)
        .add_edge(e["art_director"], e["refine_final"], condition=is_refine)
        .add_edge(e["image"], e["composite"])
        .add_edge(e["composite"], e["pick"])
        .add_edge(e["pick"], e["refine_final"])
        .add_edge(e["refine_final"], e["guardian"])
        .add_edge(e["guardian"], e["art_director"], condition=needs_refine)
        .add_edge(e["guardian"], e["copywriter"], condition=finished)
        .add_edge(e["copywriter"], e["composer"])
        .add_edge(e["composer"], e["final_gate"])
        .add_edge(e["final_gate"], e["save"], condition=is_final_checked)
        # 007 (FR-046): one re-compose with the final gate's post findings, then the gate again.
        .add_edge(e["final_gate"], e["composer"], condition=is_recompose)
        .build()
    )


def new_state(
    deps: CampaignDeps,
    run: ExecutionContext,
    brief: CampaignBrief,
    admitted: AdmissionPlan | None,
) -> CampaignState:
    rubric = admitted.brand_resolved.rubric if admitted is not None else None
    profile = (admitted.profile if admitted is not None else None) or resolve_profile(rubric)
    state = CampaignState(deps=deps, run=run, brief=brief, profile=profile, admission=admitted)
    state.generative = not plan.skips_generation(brief.channels)
    state.n = admitted.n if admitted is not None else (profile.n_default if state.generative else 0)
    state.n_reason = admitted.n_reason if admitted is not None else "default"
    state.started_at = deps.clock()
    block = state.campaign
    block.setdefault("profile", profile.snapshot(n_chosen=state.n, n_reason=state.n_reason))
    block.setdefault("pick", {"state": "none"})
    block["loopsUsed"] = 0
    block["outcome"] = None
    if run.image is not None:
        block["renderPlan"] = run.image.get("plan")
    return state


async def _drive(state: CampaignState, workflow: Any) -> None:
    async for event in workflow.run(CampaignStart(run_id=state.run_id), stream=True):
        if event.type in ("intermediate", "output") and isinstance(event.data, ProgressEvent):
            await state.run.emit(event.data.type, event.data.data)


async def execute_workflow(state: CampaignState, workflow: Any) -> None:
    """Run the graph under the cancel and deadline watch."""
    deps = state.deps
    loop = asyncio.get_running_loop()
    task = asyncio.create_task(_drive(state, workflow))
    grace_until: float | None = None
    try:
        while not task.done():
            await asyncio.wait({task}, timeout=WATCH_INTERVAL_S)
            if task.done():
                break
            if state.stop is None:
                if state.run.cancelled():
                    state.stop = "cancelled"
                elif state.active_seconds() >= state.profile.active_deadline_s:
                    state.stop = "deadline"
            if state.stop is not None:
                deps.pick_gates.close(state.run_id)
                if grace_until is None:
                    grace_until = loop.time() + CANCEL_GRACE_S
                elif loop.time() >= grace_until:
                    task.cancel()
                    break
        try:
            await task
        except asyncio.CancelledError:
            if state.stop is None:
                raise
        except Exception:  # noqa: BLE001 - runaway guard or framework error: one coded failure
            logger.exception("campaign workflow failed for run %s", state.run_id)
            state.fail("INTERNAL_ERROR", "system_failure")
    except asyncio.CancelledError:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        raise
    finally:
        deps.pick_gates.close(state.run_id)


async def _record(state: CampaignState, outcome: str) -> None:
    try:
        await state.deps.audit.record(
            state.ctx,
            "campaign.run_completed",
            target=f"run:{state.run_id}",
            after={**audit_record(state), "outcome": outcome},
        )
    except Exception:  # noqa: BLE001 - the audit write must not change the run outcome
        logger.exception("campaign audit record failed for run %s", state.run_id)


def _close_block(state: CampaignState, outcome: str | None) -> None:
    block = state.campaign
    block["loopsUsed"] = min(2, state.loops_used)
    block["activeMs"] = int(state.active_seconds() * 1000)
    block["degraded"] = state.degraded
    block["outcome"] = outcome
    if state.result_id:
        block["resultId"] = state.result_id
    if state.run.image is not None:
        state.run.image["actual"] = image_actual(state)


async def _deadline_result(state: CampaignState) -> dict[str, Any] | None:
    if not state.composited():
        return None
    if state.chosen_id is None or state.chosen_id not in state.candidates:
        state.chosen_id = best_candidate(state) or state.current_id or state.composited()[0].id
    state.outcome_hint = "needs_review"
    result = build_result(state)
    result["outcome"] = "needs_review"
    try:
        from app.campaign import hooks

        await hooks.get("save_approval").save(
            state.ctx, {**result, "runId": state.run_id}, audit_record(state)
        )
    except Exception:  # noqa: BLE001 - the terminal result still carries the summary
        logger.exception("campaign deadline save failed for run %s", state.run_id)
    return result


async def run_campaign(
    deps: CampaignDeps,
    run: ExecutionContext,
    brief: CampaignBrief,
    admitted: AdmissionPlan | None,
    *,
    executors: dict[str, Any] | None = None,
) -> KindResult:
    enable_instrumentation()
    state = new_state(deps, run, brief, admitted)
    with campaign_span(
        "run",
        run.ctx,
        run_id=run.run_id,
        jagarupa__run_kind="campaign",
        jagarupa__engine=(run.image or {}).get("requestedEngine"),
        jagarupa__loop_cap=state.loop_cap,
    ) as current:
        workflow = build_workflow(state, executors)
        await execute_workflow(state, workflow)
        credits = actual_credits(state)
        cost_usd = image_actual(state)["usd"] if run.image else 0.0
        set_span_attrs(
            current,
            jagarupa__loop=state.loops_used,
            jagarupa__credits=credits,
            jagarupa__cost_usd_total=cost_usd,
            jagarupa__degraded=state.degraded,
            jagarupa__engine=(run.image or {}).get("servedEngine"),
        )

        if state.stop == "cancelled":
            _close_block(state, "none")
            await _record(state, "cancelled")
            raise RunCancelled(credits)
        if state.stop == "deadline":
            result = await _deadline_result(state)
            if result is None:
                _close_block(state, "none")
                await _record(state, "deadline")
                raise RunFailed(
                    "RUN_DEADLINE_EXCEEDED", reason="deadline_exceeded", actual_credits=credits
                )
            _close_block(state, "needs_review")
            await _record(state, "needs_review")
            set_span_attrs(current, jagarupa__outcome="needs_review")
            return KindResult(
                actual_credits=credits,
                result=result,
                reason="deadline_exceeded",
                cost_usd=cost_usd,
            )
        if state.failure is not None:
            failure = state.failure
            _close_block(state, "none")
            await _record(state, failure.code)
            raise RunFailed(
                failure.code,
                reason=failure.reason,
                state=failure.state,
                actual_credits=0 if failure.state == "blocked" else credits,
            )
        result = state.result or build_result(state)
        outcome = result["outcome"]
        _close_block(state, outcome)
        await _record(state, outcome)
        set_span_attrs(
            current,
            jagarupa__outcome=outcome,
            jagarupa__verdict=state.verdict.verdict if state.verdict else None,
        )
        return KindResult(actual_credits=credits, result=result, reason=outcome, cost_usd=cost_usd)
