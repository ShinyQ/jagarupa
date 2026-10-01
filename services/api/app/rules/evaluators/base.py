"""Evaluator context and outcome shared by every evaluator (T018)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.rules.resolve import EffectiveRule, ResolvedRuleSet

_INDEX = re.compile(r"\[\d+\]$")
BRIEF_TEXT_FIELDS = frozenset({"claims", "facts", "keyMessage", "promo"})


def field_category(path: str) -> str:
    """`claims[0]` > claims, `copy.id.caption` > copy.caption, `ocr.shopee_main` > ocr."""
    if path.startswith("copy."):
        parts = path.split(".")
        return "copy." + _INDEX.sub("", parts[-1])
    if path.startswith("ocr"):
        return "ocr"
    return _INDEX.sub("", path.split(".")[0])


def field_lang(path: str) -> str | None:
    if path.startswith("copy."):
        parts = path.split(".")
        if len(parts) >= 3 and parts[1] in ("id", "en"):
            return parts[1]
    return None


@dataclass
class EvalContext:
    stage: str
    rules: ResolvedRuleSet
    at: date
    brief: dict[str, Any]
    texts: dict[str, str]
    flags: set[str]
    category: str | None = None
    channels: list[str] = field(default_factory=list)
    languages: list[str] = field(default_factory=lambda: ["id"])
    product: dict[str, Any] = field(default_factory=dict)
    profile: dict[str, Any] = field(default_factory=dict)

    def texts_for(self, fields: list[str]) -> list[tuple[str, str]]:
        wanted = set(fields)
        if wanted & BRIEF_TEXT_FIELDS:
            # Free text scanned as `transcript`: checked like the brief's claim and promo fields.
            wanted.add("transcript")
        return [(p, t) for p, t in self.texts.items() if t and field_category(p) in wanted]

    @property
    def promo(self) -> dict[str, Any]:
        return self.brief.get("promo") or {}


@dataclass
class Outcome:
    status: str = "pass"
    findings: list[dict[str, Any]] = field(default_factory=list)
    reason: str | None = None
    owner: str | None = None
    required_disclaimers: list[dict[str, Any]] = field(default_factory=list)
    directives: list[dict[str, Any]] = field(default_factory=list)

    @classmethod
    def na(cls, reason: str | None = "stage_not_applicable") -> Outcome:
        return cls(status="not_applicable", reason=reason)

    def settle(self) -> Outcome:
        if self.status == "pass" and self.findings:
            self.status = "fail"
        return self


def default_stages(rule: EffectiveRule) -> set[str]:
    """Stages an evaluator can run at when the rule has no `conditions.stages`."""
    params = rule.params or {}
    if rule.evaluator in ("lexicon", "brief_compare"):
        cats = set(params.get("fields") or [])
        stages = set()
        if cats & {"claims", "facts", "keyMessage", "promo"}:
            stages.add("precheck")
        if any(c.startswith("copy.") for c in cats):
            stages.add("copy")
        if "ocr" in cats:
            stages.update({"in_loop", "final"})
        return stages
    if rule.evaluator == "llm_text":
        return {"copy"}
    if rule.evaluator == "vision":
        return set(params.get("stages") or ["in_loop", "final"])
    if rule.evaluator == "profile_halal_mandatory":
        return {"precheck"}
    return {"precheck", "copy", "in_loop", "final"}
