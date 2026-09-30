"""Vision judgment sanitizing (T033): drop unknown rule ids, disallowed fix routes and
contradictions of code-decided checks into `judgeWarnings`; clamp regions; keep only criteria
that were asked for. The model never decides a code check."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.guardian.checks.base import clamp_box
from app.guardian.models import VisionFinding, VisionJudgment


@dataclass
class Sanitized:
    criteria: dict[tuple[str, str], float] = field(default_factory=dict)
    findings: list[VisionFinding] = field(default_factory=list)
    visible_text: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[dict[str, str]] = field(default_factory=list)


def region_of(values: list[float]) -> tuple[float, float, float, float] | None:
    if not values or all(v == 0 for v in values):
        return None
    return clamp_box(values)


def sanitize(
    judgment: VisionJudgment,
    allowed: dict[str, set[str]],
    criteria: set[tuple[str, str]],
    code_decided: set[str],
) -> Sanitized:
    out = Sanitized()
    for item in judgment.criteria:
        key = (item.rubric, item.criterionId)
        if key in criteria:
            out.criteria[key] = float(item.score)
        else:
            out.warnings.append({"kind": "unknown_criterion", "id": item.criterionId[:41]})
    seen: set[str] = set()
    for finding in judgment.findings:
        rid = finding.ruleId
        if rid in code_decided:
            out.warnings.append({"kind": "code_contradiction", "id": rid[:40]})
            continue
        if rid not in allowed:
            out.warnings.append({"kind": "unknown_rule", "id": rid[:40]})
            continue
        if finding.fix not in allowed[rid]:
            out.warnings.append({"kind": "disallowed_route", "id": rid[:40]})
            continue
        if rid in seen:
            continue
        seen.add(rid)
        out.findings.append(finding)
    for item in judgment.visibleText:
        out.visible_text.append({"text": item.text, "region": region_of(item.region)})
    return out
