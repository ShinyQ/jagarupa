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
from app.campaign.executors.guardian import phase_steps
from app.campaign.executors.state import CampaignState, Composed, FinalChecked, Recompose
from app.campaign.models import GuardianVerdict
from app.campaign.telemetry import campaign_span
from app.guardian.repository import latest_final_verdict

logger = logging.getLogger(__name__)


def final_route(verdict: GuardianVerdict, recompose_count: int) -> str:
    """FR-046: one re-compose when post findings are open, none is routed regenerate and no
    BLOCKER is routed none; otherwise finish."""
    findings = verdict.findings
    post = any(f.fix == "post" for f in findings)
    regenerate = any(f.fix == "regenerate" for f in findings)
    blocker_none = any(f.severity == "BLOCKER" and f.fix == "none" for f in findings)
    if verdict.verdict != "pass" and post and not regenerate and not blocker_none:
        if recompose_count == 0:
            return "composer_recompose"
    return "finish"


async def link_final_verdicts(state: CampaignState, asset_ids: list[str]) -> None:
    """Set each composed asset's `finalVerdictRef` (009 data model) to its latest final verdict,
    so the save step (011) and approvals read the verdict that judged these exact bytes. A
    re-compose writes new bytes and a new attempt, so the previous ref is ignored here."""
    repo = state.deps.repo
    try:
        verdicts = await repo.list_run_docs(state.ctx, state.run_id, "guardian_verdict")
        for asset_id in asset_ids:
            doc = await repo.get_doc(state.ctx, asset_id, "composed_asset")
            if doc is None:
                continue
            found = latest_final_verdict(verdicts, {**doc, "finalVerdictRef": None})
            if found is not None and doc.get("finalVerdictRef") != found.get("id"):
                await repo.put_doc(state.ctx, {**doc, "finalVerdictRef": found["id"]})
    except Exception:  # noqa: BLE001 - the verdict stands; save falls back to NOT_ELIGIBLE
        logger.exception("final verdict link failed for run %s", state.run_id)


async def run_final_gate(state: CampaignState, wctx: WorkflowContext) -> bool:
    """Returns True when the final verdict asks for one re-compose (007, FR-046)."""
    composed = state.compose
    if composed is None or not composed.asset_ids:
        await step(wctx, state, "final_gate", "skipped", reason_code="nothing_composed")
        return False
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
        return False
    state.final_verdict = verdict
    await link_final_verdicts(state, composed.asset_ids)
    route = final_route(verdict, state.recompose_count)
    await phase_steps(wctx, state, "final_gate", verdict)
    if state.chosen_id:
        for finding in verdict.findings:
            await out(
                wctx,
                state,
                CampaignEmitter.finding_event(
                    state.chosen_id, "final", 0, finding, channel_id=verdict.channelId
                ),
            )
        await out(
            wctx,
            state,
            CampaignEmitter.verdict_event(state.chosen_id, "final", 0, verdict, route),
        )
    await step(wctx, state, "final_gate", "completed", params={"verdict": verdict.verdict})
    if route == "composer_recompose":
        state.recompose_count += 1
        state.post_fixes = [f for f in verdict.findings if f.fix == "post"]
        return True
    return False


class FinalGateExecutor(Executor):
    def __init__(self, state: CampaignState) -> None:
        super().__init__(id="final_gate")
        self.state = state

    @handler
    async def run(
        self, msg: Composed, ctx: WorkflowContext[FinalChecked | Recompose, ProgressEvent]
    ) -> None:
        state = self.state
        if state.stopped():
            return
        recompose = await run_final_gate(state, ctx)
        if state.stopped():
            return
        if recompose:
            await ctx.send_message(Recompose(attempt=state.recompose_count + 1))
        else:
            await ctx.send_message(FinalChecked())
