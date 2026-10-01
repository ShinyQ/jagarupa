"""Record scoping shared by the reducers: in-scope runs, verdict accessors, filters and period
split. Tenant identity is already fixed by the sources (one tenant partition per load)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from app.health.query import HealthQuery, Window, day_of, parse_ts
from app.health.sources import HealthRecords

CAMPAIGN_KINDS = frozenset({"campaign", "campaign_replay"})
TERMINAL = frozenset({"succeeded", "failed", "blocked", "cancelled"})
SEVERITY_RANK = {"BLOCKER": 0, "MAJOR": 1, "MINOR": 2, "INFO": 3}


def is_campaign(run: dict[str, Any]) -> bool:
    return run.get("kind") in CAMPAIGN_KINDS


def outcome_code(run: dict[str, Any]) -> str | None:
    outcome = run.get("outcome") or {}
    return outcome.get("code") if isinstance(outcome, dict) else None


def is_completed(run: dict[str, Any], platform_codes: frozenset[str]) -> bool:
    """Completed in scope (spec Terms): succeeded or blocked, or failed for a non-platform
    reason. Cancelled and platform failures count in volume only."""
    state = run.get("state")
    if state in ("succeeded", "blocked"):
        return True
    return state == "failed" and outcome_code(run) not in platform_codes


def served_engine(run: dict[str, Any]) -> str | None:
    image = run.get("image") or {}
    return image.get("servedEngine") if isinstance(image, dict) else None


def run_brand(run: dict[str, Any], tenant_brand: str | None) -> str | None:
    for block in ("campaign", "brand"):
        value = run.get(block) or {}
        if isinstance(value, dict) and value.get("brandId"):
            return str(value["brandId"])
    return tenant_brand


def duration_ms(start: str | None, end: str | None) -> int | None:
    a, b = parse_ts(start), parse_ts(end)
    if a is None or b is None or b < a:
        return None
    return int((b - a).total_seconds() * 1000)


def inner(verdict_doc: dict[str, Any]) -> dict[str, Any]:
    """The GuardianVerdict body (stored under `verdict` by 007; flat in older shapes)."""
    body = verdict_doc.get("verdict")
    return body if isinstance(body, dict) else verdict_doc


def outcome_of(verdict_doc: dict[str, Any]) -> str | None:
    value = inner(verdict_doc).get("verdict")
    return value if isinstance(value, str) else None


def findings_of(verdict_doc: dict[str, Any]) -> list[dict[str, Any]]:
    return [f for f in inner(verdict_doc).get("findings") or [] if isinstance(f, dict)]


def attempt_of(verdict_doc: dict[str, Any]) -> int:
    return int(verdict_doc.get("attempt") or inner(verdict_doc).get("attempt") or 1)


def latest_final(verdicts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Latest attempt per final-stage subject."""
    best: dict[tuple[str, str], dict[str, Any]] = {}
    for v in verdicts:
        if v.get("stage") != "final":
            continue
        key = (str(v.get("runId")), str(v.get("subjectId")))
        current = best.get(key)
        rank = (attempt_of(v), str(v.get("createdAt") or ""))
        if current is None or rank > (attempt_of(current), str(current.get("createdAt") or "")):
            best[key] = v
    return list(best.values())


def by_run(docs: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for doc in docs:
        run_id = doc.get("runId")
        if run_id:
            out.setdefault(str(run_id), []).append(doc)
    return out


def _after_run(entry: dict[str, Any]) -> str | None:
    after = entry.get("after") or {}
    return after.get("runId") if isinstance(after, dict) else None


def slice_records(
    rec: HealthRecords, window: Window, query: HealthQuery | None, tenant_brand: str | None
) -> HealthRecords:
    """Records of one period and filter set: runs created in `window` that match the filters,
    their children by run id, and run-less entries (credits, refusals) by creation day."""
    runs = [r for r in rec.runs if window.contains(r.get("createdAt"))]
    verdicts = rec.verdicts
    composed = rec.composed
    generations = rec.generations
    if query is not None and query.brand_id:
        runs = [r for r in runs if run_brand(r, tenant_brand) == query.brand_id]
    if query is not None and query.engine_id:
        runs = [r for r in runs if served_engine(r) == query.engine_id]
        generations = [g for g in generations if g.get("engineId") == query.engine_id]
    if query is not None and query.channel_id:
        channel = query.channel_id
        in_channel = {
            str(d.get("runId")) for d in [*composed, *verdicts] if d.get("channelId") == channel
        }
        runs = [r for r in runs if r.get("id") in in_channel]
        composed = [d for d in composed if d.get("channelId") == channel]
        verdicts = [
            v for v in verdicts if v.get("stage") != "final" or v.get("channelId") == channel
        ]
    ids = {str(r.get("id")) for r in runs}

    def mine(docs: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [d for d in docs if str(d.get("runId")) in ids]

    audit = []
    for entry in rec.audit:
        run_id = _after_run(entry)
        if run_id is not None:
            if run_id in ids:
                audit.append(entry)
        elif window.contains(entry.get("createdAt")):
            audit.append(entry)
    entries = [e for e in rec.entries if window.contains(e.get("createdAt"))]
    return replace(
        rec,
        runs=runs,
        verdicts=mine(verdicts),
        composed=mine(composed),
        results=mine(rec.results),
        generations=mine(generations),
        confirmations=mine(rec.confirmations),
        usage=mine(rec.usage),
        entries=entries,
        audit=audit,
        asset_audits=mine(rec.asset_audits),
        approvals=mine(rec.approvals),
    )


def day(iso_ts: str | None) -> str | None:
    return day_of(iso_ts)
