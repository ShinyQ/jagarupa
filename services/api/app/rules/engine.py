"""Rules engine (T018, T027, T036): stage filter, deterministic phase, rule results for every
resolved rule, required disclaimers, directives, vision rules, generation constraints and banned
lists. Pre-check is deterministic only (no model, no playbook retrieval) to keep the 1 second
budget. The LLM pass (T041) is a later wave: `llm_text` rules report `not_evaluated` at the copy
stage with INFO `RUL-LLM-01` and never pass."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import date
from typing import Any

from app.rules.evaluators import registry
from app.rules.evaluators.base import EvalContext, Outcome, default_stages
from app.rules.evaluators.profile_halal import halal_directive
from app.rules.evaluators.profile_registration import registration_directive
from app.rules.evaluators.vision import vision_rule
from app.rules.findings import dedupe, make_finding, sort_findings
from app.rules.flags import brief_flags
from app.rules.resolve import EffectiveRule, ResolvedRuleSet, today_jakarta

STAGES = ("precheck", "copy", "in_loop", "final")
COPY_FIELDS = ("headline", "caption", "cta")
SYNTHETIC_TEXT = {
    "RUL-PACK-01": {
        "id": "Aturan paket {packId} belum tersedia, jadi bagian ini belum bisa dicek otomatis.",
        "en": "Rules pack {packId} is not available yet, so this part cannot be checked "
        "automatically.",
    },
    "RUL-LLM-01": {
        "id": "Pemeriksaan teks lanjutan belum berjalan; aturan yang memerlukannya belum dinilai.",
        "en": "The advanced text check did not run; rules that need it are not evaluated yet.",
    },
}


def _dump(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json", by_alias=True, exclude_none=True)
    return dict(value)


def brief_texts(brief: Any) -> dict[str, str]:
    """User-provided claim and promo text by field path (never logged or emitted)."""
    data = _dump(brief)
    out: dict[str, str] = {}
    for name in ("claims", "facts"):
        for i, value in enumerate(data.get(name) or []):
            if value:
                out[f"{name}[{i}]"] = str(value)
    if data.get("keyMessage"):
        out["keyMessage"] = str(data["keyMessage"])
    promo = data.get("promo") or {}
    if promo.get("headline"):
        out["promo"] = str(promo["headline"])
    return out


def copy_texts(copy: Any) -> dict[str, str]:
    data = _dump(copy)
    out: dict[str, str] = {}
    for lang, variant in (data.get("languages") or {}).items():
        for key in COPY_FIELDS:
            if variant.get(key):
                out[f"copy.{lang}.{key}"] = str(variant[key])
        hashtags = " ".join(str(h) for h in variant.get("hashtags") or [])
        if hashtags:
            out[f"copy.{lang}.hashtags"] = hashtags
    return out


def _synthetic_rule(rule_id: str, pack_id: str, version: int) -> EffectiveRule:
    return EffectiveRule(
        id=rule_id,
        pack_id=pack_id,
        pack_version=max(1, version),
        layer="global",
        severity="MINOR",
        rule_severity="MINOR",
        check_type="code",
        evaluator="delegated",
        params={},
        fix="none",
        target="none",
        message_key=f"rules.{rule_id}",
        verified=False,
        explain={"seller": SYNTHETIC_TEXT[rule_id]},
        fix_hint={"id": "", "en": ""},
        effective_from=date.min,
    )


@dataclass
class StageResult:
    stage: str
    rules: ResolvedRuleSet
    findings: list[dict[str, Any]] = field(default_factory=list)
    rule_results: list[dict[str, Any]] = field(default_factory=list)
    required_disclaimers: list[dict[str, Any]] = field(default_factory=list)
    directives: list[dict[str, Any]] = field(default_factory=list)
    vision_rules: list[dict[str, Any]] = field(default_factory=list)
    generation_constraints: list[dict[str, Any]] = field(default_factory=list)
    banned_lists: list[dict[str, Any]] = field(default_factory=list)
    banned_terms: dict[str, list[str]] = field(default_factory=dict)
    llm: dict[str, Any] = field(default_factory=lambda: {"status": "skipped_stage"})
    # Rules the LLM pass must judge at the copy stage (llm_text primary or secondary).
    llm_rules: list[EffectiveRule] = field(default_factory=list)

    @property
    def advice_label(self) -> bool:
        return self.rules.advice_label or any(not f["verified"] for f in self.findings)

    def document(self, playbook: dict[str, Any] | None = None) -> dict[str, Any]:
        """copy-rules.v1."""
        doc: dict[str, Any] = {
            "schemaVersion": 1,
            "stage": self.stage,
            "rulesFingerprint": self.rules.fingerprint,
            "packVersions": self.rules.pack_versions[:40],
            "findings": self.findings[:60],
            "requiredDisclaimers": self.required_disclaimers[:24],
            "directives": self.directives[:20],
            "ruleResults": self.rule_results[:120],
            "visionRules": self.vision_rules[:30],
            "generationConstraints": self.generation_constraints[:20],
            "bannedLists": self.banned_lists[:30],
            "llm": self.llm,
            "adviceLabel": self.advice_label,
        }
        if playbook is not None:
            doc["playbook"] = playbook
        return doc


def _conditions_hold(rule: EffectiveRule, ctx: EvalContext) -> bool:
    cond = rule.conditions or {}
    if cond.get("categories") and ctx.category not in cond["categories"]:
        return False
    if cond.get("channels") and not set(cond["channels"]) & set(ctx.channels):
        return False
    return not (cond.get("briefFlags") and not set(cond["briefFlags"]) <= ctx.flags)


def _stages(rule: EffectiveRule) -> set[str]:
    stages = (rule.conditions or {}).get("stages")
    return set(stages) if stages else default_stages(rule)


def _result(rule_id: str, outcome: Outcome) -> dict[str, Any]:
    out: dict[str, Any] = {"ruleId": rule_id, "status": outcome.status}
    if outcome.owner:
        out["owner"] = outcome.owner
    if outcome.reason and outcome.status != "fail":
        out["reason"] = outcome.reason
    return out


def _banned(rules: ResolvedRuleSet, ctx: EvalContext, stage_result: StageResult) -> None:
    terms: dict[str, list[str]] = {"id": [], "en": []}
    for rule in rules.active_rules:
        if rule.evaluator != "lexicon" or rule.params.get("unless", "none") != "none":
            continue
        if not any(str(f).startswith("copy.") for f in rule.params.get("fields") or []):
            continue
        if not _conditions_hold(rule, ctx):
            continue
        for lid in rule.params.get("lexiconIds") or []:
            lx = rules.lexicons.get(lid)
            if lx is None:
                continue
            stage_result.banned_lists.append(
                {"lexiconId": lid, "lang": lx.get("lang", "any"), "ruleId": rule.id}
            )
            langs = ("id", "en") if lx.get("lang", "any") == "any" else (lx["lang"],)
            for lang in langs:
                terms[lang].extend(lx.get("terms") or [])
        for lang in ("id", "en"):
            terms[lang].extend(rule.extra_terms)
    stage_result.banned_terms = {k: list(dict.fromkeys(v)) for k, v in terms.items()}


def evaluate_stage(
    rules: ResolvedRuleSet,
    stage: str,
    *,
    brief: Any,
    brand: Any = None,
    texts: dict[str, str] | None = None,
    at: date | None = None,
    shot_spec: dict[str, Any] | None = None,
) -> StageResult:
    if stage not in STAGES:
        raise ValueError(f"unknown stage {stage}")
    at = at or rules.evaluation_date or today_jakarta()
    data = _dump(brief)
    ctx = EvalContext(
        stage=stage,
        rules=rules,
        at=at,
        brief=data,
        texts=dict(texts if texts is not None else brief_texts(brief)),
        flags=brief_flags(brief, shot_spec),
        category=getattr(brand, "category", None) or rules.category,
        channels=list(data.get("channels") or rules.channels),
        languages=list(data.get("languages") or ["id"]),
        product=dict(getattr(brand, "product", None) or {}),
        profile=dict(getattr(brand, "profile", None) or {}),
    )
    result = StageResult(stage=stage, rules=rules)
    llm_rule: EffectiveRule | None = None
    for rule in rules.rules:
        status = rule.date_status(at)
        if status != rule.status:
            rule = replace(rule, status=status)
        if rule.status == "inactive":
            result.rule_results.append({"ruleId": rule.id, "status": "not_applicable",
                                        "reason": "inactive_date"})  # fmt: skip
            continue
        holds = _conditions_hold(rule, ctx)
        for params in ([rule.params] if rule.evaluator == "vision" else []) + (
            [rule.secondary_params] if rule.secondary_evaluator == "vision" else []
        ):
            if holds and params:
                vr = vision_rule(rule, params)
                if stage in ("in_loop", "final") and stage not in vr["stages"]:
                    continue
                result.vision_rules.append(vr)
        for params in (rule.params, rule.secondary_params or {}):
            text = params.get("generationConstraint") if holds else None
            if text:
                result.generation_constraints.append({"ruleId": rule.id, "text": str(text)[:200]})
        if stage not in _stages(rule):
            result.rule_results.append(
                {"ruleId": rule.id, "status": "not_applicable", "reason": "stage_not_applicable"}
            )
            continue
        if not holds:
            result.rule_results.append({"ruleId": rule.id, "status": "not_applicable"})
            continue
        outcome = registry.get(rule.evaluator)(rule, ctx)
        if stage == "copy" and "llm_text" in (rule.evaluator, rule.secondary_evaluator):
            llm_rule = llm_rule or rule
            result.llm_rules.append(rule)
        result.findings.extend(outcome.findings)
        result.required_disclaimers.extend(outcome.required_disclaimers)
        result.directives.extend(outcome.directives)
        result.rule_results.append(_result(rule.id, outcome))

    for rule in rules.active_rules:
        # Composition directives follow the brief toggles and profile on the check date at every
        # stage (the rule's stage conditions only scope its findings).
        if rule.date_status(at) == "inactive" or not _conditions_hold(rule, ctx):
            continue
        if rule.evaluator == "profile_halal" and rule.params.get("check") == (
            "mark_requires_valid_certificate"
        ):
            directive = halal_directive(rule, ctx)
        elif rule.evaluator == "profile_registration" and "display_type_on_file" in (
            rule.params.get("checks") or []
        ):
            directive = registration_directive(rule, ctx)
        else:
            directive = None
        if directive:
            result.directives.append(directive)

    for rule_id in rules.unselected_rule_ids:
        result.rule_results.append({"ruleId": rule_id, "status": "not_applicable"})

    for pack in rules.unresolved:
        synthetic = _synthetic_rule(
            "RUL-PACK-01", pack["packId"], int(pack.get("referencedVersion") or 1)
        )
        result.findings.append(
            make_finding(
                synthetic,
                "packs",
                severity="INFO",
                evidence={"missingField": pack["packId"]},
                params={"packId": pack["packId"]},
            )
        )
    if stage == "copy":
        if any(f["severity"] == "BLOCKER" for f in result.findings):
            result.llm = {"status": "skipped_blocker"}
        elif llm_rule is not None:
            result.llm = {"status": "unavailable"}
            result.findings.append(
                make_finding(
                    _synthetic_rule("RUL-LLM-01", llm_rule.pack_id, llm_rule.pack_version),
                    "copy",
                    severity="INFO",
                    evidence={"missingField": "llm"},
                )
            )
    if stage in ("precheck", "copy"):
        _banned(rules, ctx, result)
    result.findings = sort_findings(dedupe(result.findings))
    seen: set[tuple[str, str]] = set()
    directives: list[dict[str, Any]] = []
    for d in result.directives:
        key = (d["type"], str(d.get("text") or d.get("skuClusterId") or ""))
        if key not in seen:
            seen.add(key)
            directives.append(d)
    result.directives = directives
    unique: dict[tuple[str, str], dict[str, Any]] = {}
    for c in result.generation_constraints:
        unique.setdefault((c["ruleId"], c["text"]), c)
    result.generation_constraints = list(unique.values())
    return result
