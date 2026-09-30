"""Save executor (T036, FR-057, FR-058, FR-065): builds the `campaign-result.v1` result and hands
it with the audit record to the save and approval hook (default: stores the result with
`pending_approval`; 010 replaces it). A failing hook marks `save` missing (partial)."""

from __future__ import annotations

import hashlib
import json
import logging
from typing import Any, Never

from agent_framework import Executor, WorkflowContext, handler

from app.campaign import hooks
from app.campaign.events import CampaignEmitter, ProgressEvent
from app.campaign.executors.common import actual_credits, image_actual, out, step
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
    # FR-037 (007): a `refine` verdict with only post, rewrite or none findings ended the loop
    # without consuming one; it passes only when the final gate later passes.
    if (
        state.outcome_hint == "refine_post"
        and state.final_verdict is not None
        and state.final_verdict.verdict == "pass"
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


def _hash(value: Any) -> str | None:
    if value is None:
        return None
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _candidate_audit(candidate: Any) -> dict[str, Any]:
    composite = candidate.composite
    return {
        "candidateId": candidate.id,
        "index": candidate.index,
        "loop": candidate.loop,
        "stage": candidate.stage,
        "status": candidate.status,
        "presetId": candidate.shotSpec.presetId if candidate.shotSpec else None,
        "promptHash": candidate.promptHash,
        "path": candidate.path,
        "generationId": candidate.generationId,
        "safety": candidate.safety,
        "referenceAssetIds": [f"{r.role}:{r.assetId}" for r in candidate.references],
        "composite": (
            {
                "cutoutId": composite.cutoutId,
                "box": list(composite.box),
                "scale": composite.scale,
                "featherPx": composite.featherPx,
                "coreErodePx": composite.coreErodePx,
                "shadowSource": composite.shadowSource,
                "colorMatch": composite.colorMatch.model_dump(),
                "rawGenerationId": composite.rawGenerationId,
            }
            if composite is not None
            else None
        ),
        "chips": list(candidate.chips),
        "verdicts": [
            {
                "verdict": v.verdict,
                "score": v.score,
                "judge": v.judge,
                "findings": [
                    {"ruleId": f.ruleId, "severity": f.severity, "fix": f.fix} for f in v.findings
                ],
            }
            for v in candidate.verdicts
        ],
    }


def audit_record(state: CampaignState) -> dict[str, Any]:
    """FR-058 audit record: ids, hashes, enums and numbers that reference the run's documents
    (run `campaign` block, candidate, copy, result and brand snapshot docs); never free text."""
    brand = state.brand
    image = state.run.image or {}
    actual = image_actual(state) if state.run.image else {"idr": 0, "usd": 0.0}
    copy = state.copy
    final = state.final_verdict
    return {
        "runId": state.run_id,
        "brief": {
            "ref": f"run:{state.run_id}#input",
            "hash": _hash(state.brief.model_dump(mode="json", by_alias=True)),
            "channels": list(state.brief.channels),
            "languages": list(state.brief.languages),
        },
        "structuredBrief": {
            "ref": f"run:{state.run_id}#campaign.structuredBrief",
            "hash": _hash(state.campaign.get("structuredBrief")),
            "riskKinds": [r.kind for r in state.structured_brief.risks]
            if state.structured_brief
            else [],
        },
        "brandSnapshotId": state.brand_snapshot_id,
        "kitVersion": brand.kit_version if brand else None,
        "rubric": f"{brand.rubric_id}@{brand.rubric_version}"
        if brand and brand.rubric_id
        else None,
        "rulesPacks": [
            f"{p.get('packId')}@{p.get('version')}" for p in (brand.rules_packs if brand else [])
        ][:30],
        # 008: the pinned rule set of the run (run_rules_snapshot).
        "packVersions": [
            f"{p['packId']}@{p['version']}"
            for p in (state.campaign.get("rules") or {}).get("packVersions") or []
        ][:40],
        "rulesFingerprint": (state.campaign.get("rules") or {}).get("rulesFingerprint"),
        "playbook": (state.campaign.get("rules") or {}).get("playbook") or None,
        "referenceAssetIds": [f"{r.role}:{r.assetId}" for r in state.references][:10],
        # 011 FR-045: style references and their source (pinned, memory, library_fallback).
        "styleRefs": [
            {"assetId": r.get("assetId"), "source": r.get("source"), "rank": r.get("rank")}
            for r in state.campaign.get("styleRefs") or []
        ][:2],
        "finalAssetIds": list(state.final_asset_ids)[:10],
        "candidates": [_candidate_audit(c) for c in state.candidates.values()][:12],
        "engineRequested": image.get("requestedEngine"),
        "engineServed": image.get("servedEngine"),
        "engineSwitches": len(image.get("switches") or []),
        "pick": {
            "candidateId": state.picked_id,
            "auto": state.auto_pick,
            "state": (state.campaign.get("pick") or {}).get("state"),
            "by": (state.campaign.get("pick") or {}).get("by"),
        },
        "chips": [
            {"candidateId": c.id, "chip": chip}
            for c in state.candidates.values()
            for chip in c.chips
        ][:28],
        "chosenCandidateId": state.chosen_id,
        # 014 FR-054: server-set plan linkage (planId, itemId, attempt, origin, calendarVersion).
        "plan": state.campaign.get("plan"),
        "finalGate": (
            {
                "verdict": final.verdict,
                "ruleIds": [f.ruleId for f in final.findings],
            }
            if final is not None
            else None
        ),
        "copy": (
            {
                "copyId": copy.id,
                "languages": list(copy.languages),
                "rewrites": copy.rewrites,
                "firstDraftViolations": {
                    lang: v[:20] for lang, v in state.copy_first_violations.items()
                },
                "flags": copy.flags[:20],
                "disclaimerRuleIds": [d.ruleId for d in copy.disclaimers],
                "findingRuleIds": [f.ruleId for f in copy.findings],
            }
            if copy is not None
            else None
        ),
        "models": state.agent_calls[:40],
        "deployments": sorted(state.deployments),
        "degraded": state.degraded,
        "loopsUsed": state.loops_used,
        "loopCap": state.loop_cap,
        "cost": {
            "credits": actual_credits(state),
            "idr": int(actual["idr"]),
            "usd": float(actual["usd"]),
            "estimateIdr": int((image.get("estimate") or {}).get("idr") or 0),
        },
    }


async def save_final_assets(state: CampaignState, wctx: WorkflowContext) -> None:
    """011 FR-023: `save_asset` (through MCP, in-process fallback) for every composed asset,
    before the 010 approval hook creates the request. Never fails the run."""
    services = state.deps.campaign_library
    compose = state.compose
    asset_ids = list(compose.asset_ids) if compose is not None and compose.asset_ids else []
    if services is None or not asset_ids:
        return
    saved = failed = 0
    via = "in_process"
    for asset_id in asset_ids:
        try:
            output, via = await services.save_asset(state.ctx, asset_id, state.run_id)
        except Exception:  # noqa: BLE001 - FR-023: saving never fails the run
            logger.exception("save_asset failed for run %s", state.run_id)
            failed += 1
            continue
        if output.get("ok"):
            saved += 1
            state.final_asset_ids.append(output["finalAssetId"])
        else:
            failed += 1
    await step(
        wctx,
        state,
        "save",
        "completed",
        params={"phase": "save.mcp", "saved": saved, "failed": failed, "via": via},
    )


async def run_save(state: CampaignState, wctx: WorkflowContext) -> None:
    await out(wctx, state, CampaignEmitter.progress_event("save"))
    await step(wctx, state, "save", "started")
    await save_final_assets(state, wctx)
    result = build_result(state)
    try:
        with campaign_span("save", state.ctx, run_id=state.run_id, jagarupa__hook="save_approval"):
            saved = await hooks.get("save_approval").save(
                state.ctx, {**result, "runId": state.run_id}, audit_record(state)
            )
        state.result_id = saved.result_id
        # 010: results without composed assets (or replays) carry `not_applicable`.
        result["approval"] = saved.approval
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
