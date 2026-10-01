"""Safety reducer (T028, FR-018).

Sources: image Content Safety (`image_generation.safety.action` in the configured actions and the
`image.safety_*` audit entries), Guardian findings on the configured gates, and input gate blocks.
Deduplicated per source, run and subject (generation, Guardian subject or audit entry).
"""

from __future__ import annotations

from typing import Any

from app.health.models import CountBy, Safety
from app.health.reducers.percentiles import top_counts
from app.health.reducers.scope import SEVERITY_RANK, findings_of

IMAGE = "image_content_safety"
GUARDIAN = "guardian_safety"
INPUT_GATE = "input_gate"


def _worst(categories: Any) -> int:
    if not isinstance(categories, dict):
        return 0
    return max((int(v) for v in categories.values() if isinstance(v, int | float)), default=0)


def _at(doc: dict[str, Any]) -> str:
    return str(doc.get("createdAt") or "")


def _run(value: Any) -> str:
    return str(value) if value else ""


def safety_event_records(
    generations: list[dict[str, Any]],
    verdicts: list[dict[str, Any]],
    audit: list[dict[str, Any]],
    *,
    image_actions: frozenset[str],
    gates: frozenset[str],
    audit_actions: frozenset[str],
) -> dict[tuple[str, str, str], tuple[str, str]]:
    """`(source, runId, subject) -> (severity key, occurredAt)`; the run id is empty for input
    gate refusals that never created a run. A Guardian event keeps its worst severity and its
    first occurrence."""
    events: dict[tuple[str, str, str], tuple[str, str]] = {}
    for gen in generations:
        decision = gen.get("safety") or {}
        if isinstance(decision, dict) and decision.get("action") in image_actions:
            key = (IMAGE, _run(gen.get("runId")), str(gen.get("id")))
            severity = str(decision.get("worst") or _worst(decision.get("categories")))
            events[key] = (severity, _at(gen))
    for entry in audit:
        action = entry.get("action")
        if action not in audit_actions:
            continue
        after = entry.get("after") or {}
        if action == "g1.blocked":
            events[(INPUT_GATE, "", str(entry.get("id")))] = ("BLOCKER", _at(entry))
        elif str(action).startswith("image.safety_"):
            key = (IMAGE, _run(after.get("runId")), str(after.get("generationId") or entry["id"]))
            events.setdefault(key, (str(_worst(after.get("categories"))), _at(entry)))
    for v in verdicts:
        for finding in findings_of(v):
            if finding.get("gate") in gates:
                key = (GUARDIAN, _run(v.get("runId")), str(v.get("subjectId")))
                current = events.get(key)
                severity = str(finding.get("severity") or "MAJOR")
                if current is None:
                    events[key] = (severity, _at(v))
                    continue
                first = min((t for t in (current[1], _at(v)) if t), default="")
                if SEVERITY_RANK.get(severity, 9) < SEVERITY_RANK.get(current[0], 9):
                    events[key] = (severity, first)
                else:
                    events[key] = (current[0], first)
    return events


def safety_events(
    generations: list[dict[str, Any]],
    verdicts: list[dict[str, Any]],
    audit: list[dict[str, Any]],
    *,
    image_actions: frozenset[str],
    gates: frozenset[str],
    audit_actions: frozenset[str],
) -> dict[tuple[str, str, str], str]:
    """`(source, runId, subject) -> severity key`."""
    records = safety_event_records(
        generations,
        verdicts,
        audit,
        image_actions=image_actions,
        gates=gates,
        audit_actions=audit_actions,
    )
    return {key: severity for key, (severity, _) in records.items()}


def safety_event_rows(
    events: dict[tuple[str, str, str], tuple[str, str]],
) -> list[dict[str, Any]]:
    """Drill-down rows (FR-018), newest first: no text, only ids, source and severity."""
    rows = [
        {
            "occurredAt": at,
            "runId": run_id or None,
            "subjectId": subject or None,
            "source": source,
            "severity": severity,
        }
        for (source, run_id, subject), (severity, at) in events.items()
    ]
    rows.sort(key=lambda r: (r["occurredAt"], r["source"], r["runId"] or "", r["subjectId"] or ""))
    rows.reverse()
    return rows


def safety(
    generations: list[dict[str, Any]],
    verdicts: list[dict[str, Any]],
    audit: list[dict[str, Any]],
    *,
    image_actions: frozenset[str],
    gates: frozenset[str],
    audit_actions: frozenset[str],
) -> Safety:
    events = safety_events(
        generations,
        verdicts,
        audit,
        image_actions=image_actions,
        gates=gates,
        audit_actions=audit_actions,
    )
    by_source: dict[str, int] = {}
    by_severity: dict[str, int] = {}
    for (source, _, _), severity in events.items():
        by_source[source] = by_source.get(source, 0) + 1
        by_severity[severity] = by_severity.get(severity, 0) + 1
    return Safety(
        total=len(events),
        bySource=[CountBy(**c) for c in top_counts(by_source, 10)],
        bySeverity=[CountBy(**c) for c in top_counts(by_severity, 10)],
    )
