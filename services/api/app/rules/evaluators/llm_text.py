"""`llm_text` evaluator (T041): turns an LLM judgment into rule findings under engine control.

- only rule ids that were requested survive (unknown ids dropped);
- the quote must appear verbatim in the named field; offsets are computed in code;
- severity is the pack severity capped at MAJOR unless a deterministic finding of the same rule
  overlaps the span (corroborated), and the model never sets severity;
- LLM-only rules report `pass` or `fail`; secondary checks only add findings.
At the pre-check and OCR stages the evaluator is not applicable (deterministic only)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.rules.evaluators.base import EvalContext, Outcome
from app.rules.findings import dedupe, make_finding, sort_findings
from app.rules.models import SEVERITY_RANK

if TYPE_CHECKING:
    from app.rules.engine import StageResult
    from app.rules.llm import JudgeOutcome
    from app.rules.resolve import EffectiveRule


def evaluate(rule: EffectiveRule, ctx: EvalContext) -> Outcome:
    """Before the LLM pass: `not_evaluated` at the copy stage (never a pass, FR-030)."""
    if ctx.stage != "copy":
        return Outcome.na()
    return Outcome(status="not_evaluated", reason="llm_unavailable")


def _overlaps(finding: dict[str, Any], field: str, start: int, end: int) -> bool:
    ev = finding.get("evidence") or {}
    if finding.get("field") != field or "start" not in ev:
        return False
    return ev["start"] < end and start < ev["end"]


def apply_judgment(
    result: StageResult,
    requested: list[EffectiveRule],
    outcome: JudgeOutcome,
    texts: dict[str, str],
) -> None:
    """Merge the judgment into the stage result (findings, rule results, `llm` status)."""
    by_id = {r.id: r for r in requested}
    if outcome.status != "ran":
        result.llm = {"status": outcome.status}
        return
    dropped = 0
    added: list[dict[str, Any]] = []
    deterministic = [f for f in result.findings if f.get("detector") == "deterministic"]
    for item in outcome.findings:
        rule = by_id.get(str(item.get("ruleId")))
        text = texts.get(str(item.get("field")))
        quote = str(item.get("quote") or "")
        if rule is None or text is None or not quote.strip():
            dropped += 1
            continue
        start = text.find(quote)
        if start < 0:
            dropped += 1
            continue
        end = start + len(quote)
        field = str(item["field"])
        corroborated = any(
            f["ruleId"] == rule.id and _overlaps(f, field, start, end) for f in deterministic
        )
        severity = rule.severity
        if not corroborated and SEVERITY_RANK[severity] > SEVERITY_RANK["MAJOR"]:
            severity = "MAJOR"
        if corroborated:
            continue  # the deterministic finding already covers this span
        added.append(
            make_finding(
                rule,
                field,
                detector="llm",
                severity=severity,
                evidence={"quote": quote, "start": start, "end": end},
                params={"term": quote, "field": field},
            )
        )
    result.findings = sort_findings(
        dedupe([f for f in result.findings if f["ruleId"] != "RUL-LLM-01"] + added)
    )
    failed = {f["ruleId"] for f in added}
    for entry in result.rule_results:
        rule = by_id.get(entry["ruleId"])
        if rule is None:
            continue
        if rule.evaluator == "llm_text":
            entry.pop("reason", None)
            entry["status"] = "fail" if rule.id in failed else "pass"
        elif rule.id in failed:
            entry.pop("reason", None)
            entry["status"] = "fail"
    status: dict[str, Any] = {"status": "ran"}
    if outcome.deployment in ("chat", "chat-fallback"):
        status["deployment"] = outcome.deployment
    if dropped:
        status["droppedFindings"] = dropped
    result.llm = status
