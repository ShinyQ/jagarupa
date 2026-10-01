"""Eval result collector (feature 016 T028, FR-015).

Builds one `eval_result` per brief and engine from the product's own records of the eval tenant:
the run document, its persisted events (pick, Guardian verdicts and findings, engine switches, the
terminal result), the 005 generation docs (safety), the 009 composed assets and the usage ledger
(actual cost, image calls). Output references are blob paths, never signed URLs.
"""

from __future__ import annotations

import json
import logging
import re
from collections import defaultdict
from typing import Any

from app.core.ids import iso
from app.eval.config import MetricsConfig
from app.eval.models import (
    EvalResult,
    Fidelity,
    FinalGateBlock,
    Output,
    Refusal,
    Safety,
    VerdictBlock,
    Versions,
    result_id,
)

logger = logging.getLogger(__name__)

VERDICT_ORDER = ("pass", "post", "refine", "needs_review", "fail")
TRACE_ID = re.compile(r"^[0-9a-f]{32}$")
RULE_ID = re.compile(r"^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$")


def _verdict(value: Any) -> str:
    value = str(value or "")
    if value == "not_evaluated" or value not in VERDICT_ORDER:
        return "needs_review"
    return value


def _worst(values: list[str]) -> str:
    return max(values, key=VERDICT_ORDER.index)


def _score(value: Any) -> float | None:
    return float(value) if isinstance(value, int | float) else None


def _ts_ms(stamp: str | None) -> int | None:
    from datetime import datetime

    if not stamp:
        return None
    try:
        return int(datetime.fromisoformat(stamp.replace("Z", "+00:00")).timestamp() * 1000)
    except ValueError:
        return None


def first_pass(events: list[dict[str, Any]], picked: str | None) -> VerdictBlock | None:
    loop0 = [
        e["data"]
        for e in events
        if e["type"] == "guardian.verdict"
        and e["data"].get("stage") == "in_loop"
        and int(e["data"].get("loop") or 0) == 0
    ]
    chosen = [d for d in loop0 if picked and d.get("candidateId") == picked] or loop0
    if not chosen:
        return None
    d = chosen[0]
    verdict = _verdict(d.get("verdict"))
    return VerdictBlock(
        verdict=verdict,  # type: ignore[arg-type]
        brandScore=_score(d.get("score")),
        slopScore=_score(d.get("slopScore")),
        postOnly=d.get("route") == "post",
    )


def final_gate(events: list[dict[str, Any]]) -> FinalGateBlock | None:
    """Latest final-stage verdict per composed channel; the worst verdict of all channels."""
    latest: dict[str, dict[str, Any]] = {}
    for e in events:
        d = e["data"]
        if e["type"] == "guardian.verdict" and d.get("stage") == "final":
            latest[d.get("channelId") or d.get("candidateId") or "?"] = d
    if not latest:
        return None
    rows = list(latest.values())
    brand = [s for s in (_score(r.get("score")) for r in rows) if s is not None]
    slop = [s for s in (_score(r.get("slopScore")) for r in rows) if s is not None]
    failures = sorted(
        {g for r in rows for g in r.get("hardGateFailures") or [] if RULE_ID.match(str(g))}
    )
    return FinalGateBlock(
        verdict=_worst([_verdict(r.get("verdict")) for r in rows]),  # type: ignore[arg-type]
        brandScore=round(sum(brand) / len(brand), 2) if brand else None,
        slopScore=round(sum(slop) / len(slop), 2) if slop else None,
        hardGateFailures=failures,
    )


def fidelity(events: list[dict[str, Any]], fidelity_ids: list[str], generative: bool) -> Fidelity:
    """Deterministic fidelity (007): generated final subjects and open fidelity findings."""
    if not generative:
        return Fidelity()
    subjects = {
        e["data"].get("channelId") or e["data"].get("candidateId")
        for e in events
        if e["type"] == "guardian.verdict" and e["data"].get("stage") == "final"
    }
    open_by_subject: dict[str, set[str]] = defaultdict(set)
    for e in events:
        d = e["data"]
        if (
            e["type"] == "guardian.finding"
            and d.get("stage") == "final"
            and d.get("ruleId") in fidelity_ids
            and d.get("status") in (None, "open")
        ):
            open_by_subject[d.get("channelId") or d.get("candidateId")].add(d["ruleId"])
    failed = {s for s in subjects if open_by_subject.get(s)}
    return Fidelity(
        generatedSubjects=len(subjects),
        passedSubjects=len(subjects) - len(failed),
        ruleIdsOpen=sorted({r for s in failed for r in open_by_subject[s]}),
    )


def safety(generations: list[dict[str, Any]], judge_forbidden: bool = False) -> Safety:
    kept = [g for g in generations if (g.get("safety") or {}).get("action") != "discarded"]
    worst = [
        int(g["safety"]["worst"]) for g in kept if (g.get("safety") or {}).get("worst") is not None
    ]
    return Safety(
        maxSeverity=min(7, max(worst)) if worst else None,
        discards=sum(
            1 for g in generations if (g.get("safety") or {}).get("action") == "discarded"
        ),
        judgeForbidden=judge_forbidden,
    )


def usage_cost(entries: list[dict[str, Any]]) -> tuple[int, int, float, str | None]:
    """(image calls, model calls, USD, price table version) from usage ledger entries."""
    images = [e for e in entries if e.get("type") == "image_usage"]
    texts = [e for e in entries if e.get("type") != "image_usage"]
    usd = sum(float(e.get("costUsd") or 0) for e in images) + sum(
        float(e.get("usd") or 0) for e in texts
    )
    version = next((e.get("priceTableVersion") for e in images if e.get("priceTableVersion")), None)
    return len(images), len(texts), round(usd, 6), version


def pack_label(pack_versions: list[dict[str, Any]] | None) -> str | None:
    """`packId@version` list of the 008 packs behind a result (sorted, comma separated)."""
    items = sorted(
        {
            f"{p['packId']}@{p.get('version', p.get('packVersion'))}"
            for p in pack_versions or []
            if p.get("packId")
        }
    )
    return ",".join(items) or None


def refusal_packs(details: dict[str, Any] | None) -> str | None:
    """Pack versions of the 008 findings that refused an admission (`CLAIM_BLOCKED` details)."""
    findings = (details or {}).get("findings") or []
    return pack_label(
        [
            {"packId": f["packId"], "version": f.get("packVersion")}
            for f in findings
            if f.get("packId")
        ]
    )


def refused_result(
    *,
    eval_run_id: str,
    item: dict[str, Any],
    engine: str,
    tenant_id: str,
    stage: str,
    rule_ids: list[str],
    pack_fingerprint: str | None = None,
) -> EvalResult:
    """Refusal at admission: no run, no reservation, no model or image call. Rule ids come from
    the active rules hook (008 packs; the 006 seed hook only without 008)."""
    return EvalResult(
        id=result_id(eval_run_id, item["id"], engine),
        tenantId=tenant_id,
        evalRunId=eval_run_id,
        briefId=item["id"],
        briefKind=item["kind"],
        engineRequested=engine,
        refusal=Refusal(
            refused=True,
            stage=stage,
            ruleIds=[r for r in rule_ids if RULE_ID.match(r)],  # type: ignore[arg-type]
        ),
        outcome="refused",
        versions=Versions(packFingerprint=pack_fingerprint),
        createdAt=iso(),
    )


def error_result(
    *,
    eval_run_id: str,
    item: dict[str, Any],
    engine: str,
    tenant_id: str,
    run_id: str | None = None,
) -> EvalResult:
    return EvalResult(
        id=result_id(eval_run_id, item["id"], engine),
        tenantId=tenant_id,
        evalRunId=eval_run_id,
        briefId=item["id"],
        briefKind=item["kind"],
        engineRequested=engine,
        runId=run_id,
        outcome="error",
        createdAt=iso(),
    )


async def collect_run(
    services: Any,
    ctx: Any,
    *,
    eval_run_id: str,
    item: dict[str, Any],
    engine: str,
    run_id: str,
    pick_wait_ms: int,
    cfg: MetricsConfig,
    generative: bool,
) -> EvalResult:
    run = await services.runs.get(ctx, run_id)
    events = await services.events.replay(run_id, 0)
    terminal = next(
        (
            e
            for e in reversed(events)
            if e["type"] in ("run.succeeded", "run.failed", "run.cancelled")
        ),
        None,
    )
    result = ((terminal or {}).get("data") or {}).get("result") or {}
    picked = next(
        (e["data"].get("candidateId") for e in events if e["type"] == "pick.received"), None
    )
    switches = [e["data"] for e in events if e["type"] == "image.engine_switched"]
    served = result.get("engineServed") or (switches[-1].get("to") if switches else None)
    generations = (
        await services.image_generations.list_for_run(ctx, run_id)
        if services.image_generations is not None
        else []
    )
    entries = (
        await services.image_usage.list_for_run(ctx, run_id)
        if services.image_usage is not None
        else []
    )
    image_calls, model_calls, usd, price_version = usage_cost(entries)
    assets: list[dict[str, Any]] = []
    composer = getattr(services, "composer", None)
    if composer is not None:
        assets = await composer.repo.run_assets(ctx, run_id)
    primary_channel = item["brief"]["channels"][0]
    outputs = [
        Output(
            assetRef=f"assets/{ctx.tenant_id}/{a['file']['ref']}",
            channelId=a["channelId"],
            primary=a["channelId"] == primary_channel,
        )
        for a in assets
        if (a.get("file") or {}).get("ref") and a.get("channelId")
    ]
    refusal = Refusal()
    outcome: str
    if run.state == "succeeded" and result.get("outcome") in ("passed", "needs_review", "partial"):
        outcome = result["outcome"]
    elif run.state == "blocked":
        blockers = [
            e["data"]["ruleId"]
            for e in events
            if e["type"] == "guardian.finding" and e["data"].get("severity") == "BLOCKER"
        ]
        refusal = Refusal(
            refused=True,
            stage="guardian" if any(e["type"] == "guardian.verdict" for e in events) else "other",
            ruleIds=sorted({r for r in blockers if RULE_ID.match(r)}),
            modelCallsBefore=model_calls,
            imageCallsBefore=image_calls,
            creditsCharged=float(run.credits.actual or 0),
        )
        outcome = "refused"
    else:
        outcome = "error"
    start_ms, end_ms = _ts_ms(run.createdAt), _ts_ms(run.endedAt)
    latency = max(0, end_ms - start_ms - pick_wait_ms) if start_ms is not None and end_ms else None
    calibration = next(
        (
            e["data"].get("calibrationStatus")
            for e in reversed(events)
            if e["type"] == "guardian.verdict" and e["data"].get("calibrationStatus")
        ),
        None,
    )
    trace_id = getattr(run, "traceId", None)
    # 008 rules pinned for the run at the brand-context step (fingerprint of the resolved packs).
    rules_block = (getattr(run, "campaign", None) or {}).get("rules") or {}
    pack_fp = rules_block.get("rulesFingerprint") or pack_label(rules_block.get("packVersions"))
    loops = result.get("loopsUsed", (getattr(run, "campaign", None) or {}).get("loopsUsed"))
    return EvalResult(
        id=result_id(eval_run_id, item["id"], engine),
        tenantId=ctx.tenant_id,
        evalRunId=eval_run_id,
        briefId=item["id"],
        briefKind=item["kind"],
        engineRequested=engine,
        engineServed=served or (engine if generative else None),
        engineSwitches=len(switches),
        runId=run_id,
        refusal=refusal,
        outcome=outcome,  # type: ignore[arg-type]
        loopsUsed=int(loops) if isinstance(loops, int) else None,
        firstPass=first_pass(events, picked),
        finalGate=final_gate(events),
        fidelity=fidelity(events, cfg.fidelity_rule_ids, generative),
        safety=safety(generations),
        latencyMs=latency,
        costUsd=usd,
        costIdr=float(services.pricing.idr(usd)) if hasattr(services, "pricing") else None,
        composedAssets=len(outputs),
        outputs=outputs,
        versions=Versions(
            calibrationStatus=calibration
            if calibration in ("uncalibrated", "calibrated")
            else None,
            priceTableVersion=price_version,
            packFingerprint=pack_fp,
        ),
        traceId=trace_id if isinstance(trace_id, str) and TRACE_ID.match(trace_id) else None,
        createdAt=iso(),
    )


def jsonl(results: list[EvalResult]) -> bytes:
    """`platform/eval/runs/<evalRunId>/results.jsonl`: one result per line without human labels."""
    lines = []
    for r in results:
        doc = r.doc()
        doc.pop("humanLabels", None)
        lines.append(json.dumps(doc, separators=(",", ":"), ensure_ascii=False))
    return ("\n".join(lines) + "\n").encode("utf-8")
