"""`vision` evaluator (T042): vision rules are judged by the 007 vision judges with the pack
instruction. At in-loop and final the rule reports `delegated` to 007 and is handed over as a
copy-rules.v1 `visionRule` (also for `secondaryEvaluator: vision`), with its generation
constraint for the Art Director shot spec. Other stages are not applicable."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.rules.evaluators.base import EvalContext, Outcome

if TYPE_CHECKING:
    from app.rules.resolve import EffectiveRule


def evaluate(rule: EffectiveRule, ctx: EvalContext) -> Outcome:
    stages = set(rule.params.get("stages") or ["in_loop", "final"])
    if ctx.stage not in stages:
        return Outcome.na()
    return Outcome(status="delegated", owner="007")


def vision_rule(rule: EffectiveRule, params: dict[str, Any]) -> dict[str, Any]:
    """copy-rules.v1 `visionRule` from a `vision` evaluator or secondary params."""
    fix = rule.fix if rule.fix in ("post", "regenerate", "rewrite") else "none"
    return {
        "ruleId": rule.id,
        "severity": rule.severity,
        "instruction": str((params.get("instruction") or {}).get("en") or "")[:600],
        "stages": list(params.get("stages") or ["in_loop", "final"]),
        "referenceAsset": params.get("referenceAsset") or "none",
        "fix": fix,
        "messageKey": rule.message_key,
        "verified": rule.verified,
        "packId": rule.pack_id,
        "packVersion": rule.pack_version,
    }
