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
    events: dict[tuple[str, str, str], str] = {}
    for gen in generations:
        decision = gen.get("safety") or {}
        if isinstance(decision, dict) and decision.get("action") in image_actions:
            key = (IMAGE, str(gen.get("runId")), str(gen.get("id")))
            events[key] = str(decision.get("worst") or _worst(decision.get("categories")))
    for entry in audit:
        action = entry.get("action")
        if action not in audit_actions:
            continue
        after = entry.get("after") or {}
        if action == "g1.blocked":
            events[(INPUT_GATE, "", str(entry.get("id")))] = "BLOCKER"
        elif str(action).startswith("image.safety_"):
            key = (IMAGE, str(after.get("runId")), str(after.get("generationId") or entry["id"]))
            events.setdefault(key, str(_worst(after.get("categories"))))
    for v in verdicts:
        for finding in findings_of(v):
            if finding.get("gate") in gates:
                key = (GUARDIAN, str(v.get("runId")), str(v.get("subjectId")))
                current = events.get(key)
                severity = str(finding.get("severity") or "MAJOR")
                if current is None or SEVERITY_RANK.get(severity, 9) < SEVERITY_RANK.get(
                    current, 9
                ):
                    events[key] = severity
    return events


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
