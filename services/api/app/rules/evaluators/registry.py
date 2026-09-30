"""Evaluator registry (T018): every evaluator id of `rules-evaluators.v1` maps to one
implementation `(rule, ctx) -> Outcome` (contract-tested)."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from app.rules.evaluators import (
    brief_compare,
    delegated,
    lexicon,
    llm_text,
    profile_halal,
    profile_registration,
    required_disclaimer,
    vision,
)

if TYPE_CHECKING:
    from app.rules.evaluators.base import EvalContext, Outcome
    from app.rules.resolve import EffectiveRule

Evaluate = Callable[["EffectiveRule", "EvalContext"], "Outcome"]

REGISTRY: dict[str, Evaluate] = {
    "lexicon": lexicon.evaluate,
    "brief_compare": brief_compare.evaluate,
    "profile_halal": profile_halal.evaluate,
    "profile_halal_mandatory": profile_halal.evaluate_mandatory,
    "profile_registration": profile_registration.evaluate,
    "required_disclaimer": required_disclaimer.evaluate,
    "llm_text": llm_text.evaluate,
    "vision": vision.evaluate,
    "delegated": delegated.evaluate,
}


def get(evaluator: str) -> Evaluate:
    return REGISTRY[evaluator]
