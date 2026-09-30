"""`delegated` evaluator (T042): rules owned by 003 (consent), 007 (product fidelity, brand
integrity) or 009 (channel specs, halal compositing) report `delegated` with the owner at every
stage they apply to; the owner's own gate decides. Never a pass."""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.rules.evaluators.base import EvalContext, Outcome

if TYPE_CHECKING:
    from app.rules.resolve import EffectiveRule


def evaluate(rule: EffectiveRule, ctx: EvalContext) -> Outcome:
    del ctx
    return Outcome(status="delegated", owner=str(rule.params.get("owner") or "007"))
