"""Refusals reducer (T027, research R5, FR-017).

Refused briefs are `g1.blocked` (input gate) and `rules.precheck_refused` (BLOCKER pre-check)
audit entries. Rate = refusals / (refusals + admitted campaign runs). Top rule ids come from the
pre-check entries' `after.ruleIds` (no text is stored or read).
"""

from __future__ import annotations

from typing import Any

from app.health.models import CountBy, Refusals
from app.health.reducers.percentiles import rate, top_counts
from app.health.reducers.scope import is_campaign

INPUT_GATE = "g1.blocked"
PRECHECK = "rules.precheck_refused"


def refusals(
    audit: list[dict[str, Any]], runs: list[dict[str, Any]], actions: frozenset[str]
) -> Refusals:
    refused = [e for e in audit if e.get("action") in actions]
    input_gate = sum(1 for e in refused if e.get("action") == INPUT_GATE)
    precheck = sum(1 for e in refused if e.get("action") == PRECHECK)
    counts: dict[str, int] = {}
    for entry in refused:
        after = entry.get("after") or {}
        for rule_id in dict.fromkeys(after.get("ruleIds") or []):
            counts[str(rule_id)] = counts.get(str(rule_id), 0) + 1
    admitted = sum(1 for r in runs if is_campaign(r))
    n = len(refused) + admitted
    return Refusals(
        count=len(refused),
        rate=rate(len(refused), n),
        n=n,
        inputGate=input_gate,
        precheck=precheck,
        topRules=[CountBy(**c) for c in top_counts(counts)],
    )
