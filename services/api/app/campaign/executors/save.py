"""Save executor (T036, FR-057, FR-058, FR-065): builds the `campaign-result.v1` result and hands
it with the audit record to the save and approval hook (default: stores the result with
`pending_approval`; 010 replaces it). A failing hook marks `save` missing (partial)."""

from __future__ import annotations

import logging
from typing import Any, Never

from agent_framework import Executor, WorkflowContext, handler

from app.campaign import hooks
from app.campaign.events import CampaignEmitter, ProgressEvent
from app.campaign.executors.common import image_actual, out, step
from app.campaign.executors.state import CampaignState, CampaignSummary, FinalChecked
from app.campaign.models import CampaignResult, new_id
from app.campaign.telemetry import campaign_span

logger = logging.getLogger(__name__)


def outcome(state: CampaignState) -> str:
    if state.missing:
        return "partial"
    if not state.generative:
        return "needs_review"
    if state.chosen_id is None:
        return "none"
    # The final gate passes only when it said `pass`; `None` means nothing was composed and the
    # step was skipped. `not_evaluated` is never a pass (constitution V).
    if state.outcome_hint == "passed" and (
        state.final_verdict is None or state.final_verdict.verdict == "pass"
    ):
        return "passed"
    return "needs_review"


def findings_summary(state: CampaignState) -> dict[str, int]:
    counts = {"blocker": 0, "major": 0, "minor": 0}
    findings: list[Any] = []
    chosen = state.candidates.get(state.chosen_id or "")
    if chosen is not None and chosen.verdicts:
        findings.extend(chosen.verdicts[-1].findings)
    if state.copy is not None:
        findings.extend(state.copy.findings)
    if state.final_verdict is not None:
        findings.extend(state.final_verdict.findings)
    for finding in findings:
        key = finding.severity.lower()
        if key in counts:
            counts[key] += 1
    return counts


def build_result(state: CampaignState, *, saved: bool = True) -> dict[str, Any]:
    state.result_id = state.result_id or new_id("result")
    image = state.run.image or {}
    estimate_idr = int((image.get("estimate") or {}).get("idr") or 0)
    chosen = state.candidates.get(state.chosen_id or "")
    compose = state.compose
    composition = compose.composition if compose is not None else "pending"
    if not state.generative and chosen is None and composition == "pending":
        composition = "pending"
    result = {
        "resultId": state.result_id,
        "outcome": outcome(state),
        "candidateId": chosen.id if chosen is not None else None,
        "pickedCandidateId": state.picked_id,
        "autoPick": state.auto_pick,
        "loopsUsed": min(2, state.loops_used),
        "loopCap": max(1, min(2, state.loop_cap)),
        "copyId": state.copy.id if state.copy is not None else None,
        "composition": composition,
        "composedAssetIds": list(compose.asset_ids) if compose and compose.asset_ids else None,
        "approval": "pending_approval" if saved else "not_applicable",
        "missing": list(dict.fromkeys(state.missing)) or None,
        "findings": findings_summary(state),
        "cost": {
            "idr": int(image_actual(state)["idr"]) if state.run.image else 0,
            "estimateIdr": estimate_idr,
        },
        "engineServed": image.get("servedEngine"),
        "degraded": state.degraded,
        "replay": False,
    }
    return CampaignResult.model_validate(
        {k: v for k, v in result.items() if v is not None}
    ).model_dump(mode="json", exclude_none=True)


def audit_record(state: CampaignState) -> dict[str, Any]:
    """FR-058: references to the run's documents, never free text."""
    brand = state.brand
    image = state.run.image or {}
    return {
        "runId": state.run_id,
        "brandSnapshotId": state.brand_snapshot_id,
        "kitVersion": brand.kit_version if brand else None,
        "rulesPacks": [
            f"{p.get('packId')}@{p.get('version')}" for p in (brand.rules_packs if brand else [])
        ][:30],
        "referenceAssetIds": [r.assetId for r in state.references][:10],
        "candidateIds": list(state.candidates)[:12],
        "promptHashes": [c.promptHash for c in state.candidates.values() if c.promptHash][:12],
        "generationIds": [c.generationId for c in state.candidates.values() if c.generationId][:12],
        "engineRequested": image.get("requestedEngine"),
        "engineServed": image.get("servedEngine"),
        "pickedCandidateId": state.picked_id,
        "autoPick": state.auto_pick,
        "chips": sum(len(c.chips) for c in state.candidates.values()),
        "verdicts": [
            {"candidateId": c.id, "verdict": v.verdict, "ruleIds": [f.ruleId for f in v.findings]}
            for c in state.candidates.values()
            for v in c.verdicts
        ][:12],
        "copyId": state.copy.id if state.copy else None,
        "deployments": sorted(state.deployments),
        "loopsUsed": state.loops_used,
        "loopCap": state.loop_cap,
    }


async def run_save(state: CampaignState, wctx: WorkflowContext) -> None:
    await out(wctx, state, CampaignEmitter.progress_event("save"))
    await step(wctx, state, "save", "started")
    result = build_result(state)
    try:
        with campaign_span("save", state.ctx, run_id=state.run_id, jagarupa__hook="save_approval"):
            saved = await hooks.get("save_approval").save(
                state.ctx, {**result, "runId": state.run_id}, audit_record(state)
            )
        state.result_id = saved.result_id
    except Exception:  # noqa: BLE001 - FR-065 partial outcome
        logger.exception("save hook failed for run %s", state.run_id)
        state.missing.append("save")
        state.result = build_result(state, saved=False)
        await step(wctx, state, "save", "failed", reason_code="hook_failed")
        return
    state.result = result
    await step(wctx, state, "save", "completed")


class SaveExecutor(Executor):
    def __init__(self, state: CampaignState) -> None:
        super().__init__(id="save")
        self.state = state

    @handler
    async def run(
        self, msg: FinalChecked, ctx: WorkflowContext[Never, ProgressEvent | CampaignSummary]
    ) -> None:
        state = self.state
        if state.stopped():
            return
        await run_save(state, ctx)
        await ctx.yield_output(CampaignSummary(result_id=state.result_id))
