"""Rule set resolution (research R3, T014).

select (selection.yaml by the brand's business category, tenant and brand packs, brand references,
channel pass-through) > latest effective version per pack > merge in layer order global > category
> tenant > brand (rules by id, first definition owns it; later layers only through tighten-only
`ruleExtensions`; lexicons, disclaimers, parameters and confirm reasons by id, first wins) > 004
kit banned terms as lexicon additions per group > rule date status (Asia/Jakarta, notice windows)
> fingerprint. Unresolved references (channel packs before 009, missing packs) are kept with
`resolved: false` and a `pack_unresolved` warning; the engine adds INFO `RUL-PACK-01`.
"""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

from app.rules.models import SEVERITY_RANK
from app.rules.validate import LAYER_ORDER, extension_errors

if TYPE_CHECKING:
    from app.rules.selection import Selection
    from app.rules.store import PackStore, PackVersion

JAKARTA = ZoneInfo("Asia/Jakarta")
# 004 kit banned groups merged into pack lexicons (data-model section 3 note).
GROUP_LEXICON: dict[str, str] = {
    "superlatives": "superlatives_umkm",
    "health": "food_health_claims",
    "cosmetic_medical": "cosmetic_medical_claims",
    "origin_claims": "origin_claims",
}
WARNING_KEY = "rules.warnings.{code}"


def today_jakarta() -> date:
    return datetime.now(JAKARTA).date()


def _d(value: Any) -> date | None:
    if value in (None, ""):
        return None
    return value if isinstance(value, date) else date.fromisoformat(str(value)[:10])


@dataclass
class EffectiveRule:
    id: str
    pack_id: str
    pack_version: int
    layer: str
    severity: str
    check_type: str
    evaluator: str
    params: dict[str, Any]
    fix: str
    target: str
    message_key: str
    verified: bool
    explain: dict[str, Any]
    fix_hint: dict[str, Any]
    effective_from: date
    effective_to: date | None = None
    notice_days: int = 0
    title: dict[str, Any] = field(default_factory=dict)
    topic: str | None = None
    secondary_evaluator: str | None = None
    secondary_params: dict[str, Any] | None = None
    conditions: dict[str, Any] = field(default_factory=dict)
    confirm_reason_ids: list[str] = field(default_factory=list)
    source_citations: list[str] = field(default_factory=list)
    # Confirm reasons of this rule flagged `requiresText` in the resolved packs.
    text_reason_ids: list[str] = field(default_factory=list)
    maps_to: list[str] = field(default_factory=list)
    extra_terms: list[str] = field(default_factory=list)
    removed_exceptions: list[str] = field(default_factory=list)
    extended_by: list[str] = field(default_factory=list)
    rule_severity: str = ""
    status: str = "active"

    def date_status(self, at: date) -> str:
        if self.effective_to is not None and at > self.effective_to:
            return "inactive"
        if at >= self.effective_from:
            return "active"
        if self.notice_days and at >= self.effective_from - timedelta(days=self.notice_days):
            return "notice"
        return "inactive"

    def to_doc(self) -> dict[str, Any]:
        doc: dict[str, Any] = {
            "ruleId": self.id,
            "packId": self.pack_id,
            "packVersion": self.pack_version,
            "severity": self.severity,
            "checkType": self.check_type,
            "evaluator": self.evaluator,
            "params": self.params,
            "fix": self.fix,
            "target": self.target,
            "messageKey": self.message_key,
            "verified": self.verified,
            "conditions": self.conditions,
            "status": self.status,
            "extendedBy": list(self.extended_by),
        }
        if self.secondary_evaluator:
            doc["secondaryEvaluator"] = self.secondary_evaluator
            doc["secondaryParams"] = self.secondary_params
        if self.extra_terms:
            doc["extraTerms"] = list(self.extra_terms)
        return doc


@dataclass
class ResolvedRuleSet:
    fingerprint: str
    evaluation_date: date
    packs: list[dict[str, Any]]
    rules: list[EffectiveRule]
    lexicons: dict[str, dict[str, Any]]
    disclaimers: dict[str, dict[str, Any]]
    parameters: dict[str, dict[str, Any]]
    confirm_reasons: dict[str, dict[str, Any]]
    warnings: list[dict[str, Any]]
    category: str | None = None
    channels: list[str] = field(default_factory=list)
    # Platform rule ids whose pack is not selected for this brand (for example halal rules for
    # fashion): reported `not_applicable`, so a rubric gate never lacks a rules result.
    unselected_rule_ids: list[str] = field(default_factory=list)

    @property
    def pack_versions(self) -> list[dict[str, Any]]:
        return [
            {"packId": p["packId"], "version": p["version"]}
            for p in self.packs
            if p.get("resolved") and p.get("version")
        ]

    @property
    def unresolved(self) -> list[dict[str, Any]]:
        return [p for p in self.packs if not p.get("resolved")]

    @property
    def advice_label(self) -> bool:
        return any(not r.verified for r in self.rules) or any(
            p.get("verified") is False for p in self.packs if p.get("resolved")
        )

    def rule(self, rule_id: str) -> EffectiveRule | None:
        return next((r for r in self.rules if r.id == rule_id), None)

    @property
    def active_rules(self) -> list[EffectiveRule]:
        return [r for r in self.rules if r.status != "inactive"]

    @property
    def summary(self) -> dict[str, Any]:
        """resolved-rules.v1."""
        rules = self.active_rules
        return {
            "schemaVersion": 1,
            "fingerprint": self.fingerprint,
            "evaluationDate": self.evaluation_date.isoformat(),
            "packs": [dict(p) for p in self.packs][:40],
            "ruleCount": {
                "total": len(rules),
                "unverified": sum(1 for r in rules if not r.verified),
                "blocker": sum(1 for r in rules if r.severity == "BLOCKER"),
                "major": sum(1 for r in rules if r.severity == "MAJOR"),
                "minor": sum(1 for r in rules if r.severity == "MINOR"),
                "delegated": sum(1 for r in rules if r.evaluator == "delegated"),
                "notices": sum(1 for r in rules if r.status == "notice"),
            },
            "warnings": [dict(w) for w in self.warnings][:30],
        }

    def event_data(self) -> dict[str, Any]:
        """`rules.resolved` payload: references and counts only."""
        rules = self.active_rules
        packs = []
        for p in self.packs[:40]:
            item = {"packId": p["packId"], "resolved": bool(p.get("resolved"))}
            if p.get("resolved") and p.get("version"):
                item["version"] = p["version"]
            packs.append(item)
        return {
            "fingerprint": self.fingerprint,
            "packs": packs,
            "ruleCount": len(rules),
            "unverifiedCount": sum(1 for r in rules if not r.verified),
            "warnings": len(self.warnings),
        }

    def snapshot_doc(self, run_id: str) -> dict[str, Any]:
        """Body of the `run_rules_snapshot` document (data-model section 3) without `tenantId`
        and `createdAt`, which the caller adds."""
        return {
            "id": f"rrs-{run_id}",
            "type": "run_rules_snapshot",
            "runId": run_id,
            "summary": self.summary,
            "effectiveRules": [r.to_doc() for r in self.active_rules],
            "lexicons": self.lexicons,
            "disclaimers": {k: v.get("text") for k, v in self.disclaimers.items()},
            "parameters": self.parameters,
        }


@dataclass
class ResolveInput:
    tenant_id: str | None
    brand_id: str | None = None
    category: str | None = None
    channels: list[str] = field(default_factory=list)
    brand_refs: list[dict[str, Any]] = field(default_factory=list)
    banned_groups: dict[str, dict[str, Any]] = field(default_factory=dict)
    at: date | None = None

    def cache_key(self, publish_seq: int) -> str:
        payload = {
            "t": self.tenant_id,
            "b": self.brand_id,
            "c": self.category,
            "ch": sorted(self.channels),
            "r": sorted(f"{r.get('packId')}@{r.get('version')}" for r in self.brand_refs),
            "g": _banned_hash(self.banned_groups),
            "d": (self.at or today_jakarta()).isoformat(),
            "s": publish_seq,
        }
        return json.dumps(payload, sort_keys=True)


def _banned_hash(groups: dict[str, dict[str, Any]]) -> str:
    data = {
        g: sorted([*(spec.get("id") or []), *(spec.get("en") or [])])
        for g, spec in sorted((groups or {}).items())
        if g in GROUP_LEXICON
    }
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def pick_version(versions: list[PackVersion], at: date) -> PackVersion | None:
    """Latest version effective on `at`; before any version is effective the first version
    (a future version never replaces the current one early); None when all have ended."""
    if not versions:
        return None
    effective = [
        v
        for v in versions
        if _d(v.body.get("effectiveFrom")) <= at
        and (_d(v.body.get("effectiveTo")) is None or at <= _d(v.body.get("effectiveTo")))
    ]
    if effective:
        return max(effective, key=lambda v: v.version)
    started = [v for v in versions if _d(v.body.get("effectiveFrom")) <= at]
    if started:
        return None
    return min(versions, key=lambda v: v.version)


def _warning(code: str, pack_id: str | None = None, rule_id: str | None = None) -> dict[str, Any]:
    out: dict[str, Any] = {"code": code, "messageKey": WARNING_KEY.format(code=code)}
    if pack_id:
        out["packId"] = pack_id
    if rule_id:
        out["ruleId"] = rule_id
    return out


def _rule_from(body: dict[str, Any], rule: dict[str, Any], version: int) -> EffectiveRule:
    sources = {s["id"]: s["citation"] for s in body.get("sources") or []}
    return EffectiveRule(
        id=rule["id"],
        pack_id=body["packId"],
        pack_version=version,
        layer=body["layer"],
        severity=rule["severity"],
        rule_severity=rule["severity"],
        check_type=rule["checkType"],
        evaluator=rule["evaluator"],
        params=copy.deepcopy(rule["params"]),
        fix=rule["fix"],
        target=rule["target"],
        message_key=rule["messageKey"],
        verified=bool(rule["verified"]),
        explain=copy.deepcopy(rule["explain"]),
        fix_hint=copy.deepcopy(rule["fixHint"]),
        effective_from=_d(rule["effectiveFrom"]) or date.min,
        effective_to=_d(rule.get("effectiveTo")),
        notice_days=int(rule.get("noticeDays") or 0),
        title=copy.deepcopy(rule.get("title") or {}),
        topic=rule.get("topic"),
        secondary_evaluator=rule.get("secondaryEvaluator"),
        secondary_params=copy.deepcopy(rule.get("secondaryParams")),
        conditions=copy.deepcopy(rule.get("conditions") or {}),
        confirm_reason_ids=list(rule.get("confirmReasonIds") or []),
        source_citations=[sources[s][:200] for s in rule.get("sourceIds", []) if s in sources][:5],
        maps_to=list(rule.get("mapsTo") or []),
    )


def _apply_extension(
    rule: EffectiveRule, ext: dict[str, Any], pack_id: str, version: int
) -> list[dict[str, Any]]:
    base = {
        "severity": rule.severity,
        "evaluator": rule.evaluator,
        "conditions": rule.conditions,
    }
    if extension_errors(ext, base, pack_id):
        return [_warning("weakening_ignored", pack_id, rule.id)]
    raise_to = ext.get("raiseSeverityTo")
    if raise_to and SEVERITY_RANK[raise_to] > SEVERITY_RANK[rule.severity]:
        rule.severity = raise_to
    for term in ext.get("addTerms") or []:
        if term not in rule.extra_terms:
            rule.extra_terms.append(term)
    for term in ext.get("removeExceptions") or []:
        if term not in rule.removed_exceptions:
            rule.removed_exceptions.append(term)
    for key, values in (ext.get("widenConditions") or {}).items():
        rule.conditions[key] = list(dict.fromkeys([*rule.conditions.get(key, []), *values]))
    rule.extended_by.append(f"{pack_id}@{version}")
    return []


def select_pack_ids(
    store: PackStore, selection: Selection, spec: ResolveInput
) -> tuple[list[str], list[str], dict[str, int]]:
    """(pack ids to resolve, channel pack ids passed through, referenced minimum versions)."""
    ids = list(selection.for_brand(spec.category, None))
    channels: list[str] = []
    for channel in spec.channels:
        channels.extend(selection.channels.get(channel, ()))
    referenced: dict[str, int] = {}
    for ref in spec.brand_refs:
        pack_id = str(ref.get("packId") or "")
        if not pack_id:
            continue
        if ref.get("version"):
            referenced[pack_id] = int(ref["version"])
        if pack_id.startswith("channel/") or ref.get("scope") == "channel":
            channels.append(pack_id)
        elif pack_id not in ids:
            ids.append(pack_id)
    if spec.tenant_id:
        tenant_pack = f"tenant/{spec.tenant_id}"
        if store.latest(tenant_pack, spec.tenant_id) is not None and tenant_pack not in ids:
            ids.append(tenant_pack)
        for pack_id in store.tenant_packs(spec.tenant_id):
            if not pack_id.startswith("brand/") or pack_id in ids:
                continue
            latest = store.latest(pack_id, spec.tenant_id)
            bound = ((latest.body.get("binding") if latest else None) or {}).get("brandId")
            if latest is not None and spec.brand_id and bound == spec.brand_id:
                ids.append(pack_id)
    return ids, list(dict.fromkeys(channels)), referenced


def resolve_rule_set(store: PackStore, selection: Selection, spec: ResolveInput) -> ResolvedRuleSet:
    at = spec.at or today_jakarta()
    ids, channel_ids, referenced = select_pack_ids(store, selection, spec)
    warnings: list[dict[str, Any]] = []
    packs: list[dict[str, Any]] = []
    chosen: list[PackVersion] = []
    for pack_id in ids:
        pv = pick_version(store.versions(pack_id, spec.tenant_id), at)
        if pv is None:
            layer = "tenant" if pack_id.startswith(("tenant/", "brand/")) else "global"
            entry: dict[str, Any] = {
                "packId": pack_id,
                "layer": "brand" if pack_id.startswith("brand/") else layer,
                "resolved": False,
                "reason": "pack_unresolved",
            }
            if pack_id in referenced:
                entry["referencedVersion"] = referenced[pack_id]
            packs.append(entry)
            warnings.append(_warning("pack_unresolved", pack_id))
            continue
        entry = {
            "packId": pv.pack_id,
            "version": pv.version,
            "layer": pv.layer,
            "resolved": True,
            "verified": bool(pv.body.get("verified")),
            "fingerprint": pv.fingerprint,
        }
        if pack_id in referenced:
            entry["referencedVersion"] = referenced[pack_id]
            entry["lagging"] = referenced[pack_id] < pv.version
            if entry["lagging"]:
                warnings.append(_warning("reference_lagging", pack_id))
        packs.append(entry)
        chosen.append(pv)
    for pack_id in channel_ids:
        entry = {"packId": pack_id, "layer": "channel", "resolved": False}
        if pack_id in referenced:
            entry["referencedVersion"] = referenced[pack_id]
        entry["reason"] = "pack_unresolved"
        packs.append(entry)
        warnings.append(_warning("pack_unresolved", pack_id))

    chosen.sort(key=lambda v: LAYER_ORDER[v.layer])
    rules: dict[str, EffectiveRule] = {}
    lexicons: dict[str, dict[str, Any]] = {}
    disclaimers: dict[str, dict[str, Any]] = {}
    parameters: dict[str, dict[str, Any]] = {}
    reasons: dict[str, dict[str, Any]] = {}
    for pv in chosen:
        body = pv.body
        platform = pv.layer in ("global", "category")
        for lx in body.get("lexicons") or []:
            lexicons.setdefault(lx["id"], {**copy.deepcopy(lx), "packId": pv.pack_id})
        if platform:
            for d in body.get("disclaimers") or []:
                disclaimers.setdefault(
                    d["id"], {**copy.deepcopy(d), "packId": pv.pack_id, "packVersion": pv.version}
                )
        for key, value in (body.get("parameters") or {}).items():
            if key in parameters and not platform:
                warnings.append(_warning("reference_ignored", pv.pack_id))
                continue
            parameters.setdefault(key, copy.deepcopy(value))
        for reason in body.get("confirmReasons") or []:
            reasons.setdefault(reason["id"], copy.deepcopy(reason))
        for rule in body.get("rules") or []:
            if rule["id"] in rules:
                code = (
                    "severity_conflict"
                    if rules[rule["id"]].severity != rule["severity"]
                    else "reference_ignored"
                )
                warnings.append(_warning(code, pv.pack_id, rule["id"]))
                continue
            rules[rule["id"]] = _rule_from(body, rule, pv.version)
        for ext in body.get("ruleExtensions") or []:
            target = rules.get(ext["ruleId"])
            if target is None or target.pack_id == pv.pack_id:
                warnings.append(_warning("weakening_ignored", pv.pack_id, ext["ruleId"]))
                continue
            warnings.extend(_apply_extension(target, ext, pv.pack_id, pv.version))

    for group, spec_terms in (spec.banned_groups or {}).items():
        lexicon_id = GROUP_LEXICON.get(group)
        if lexicon_id is None or lexicon_id not in lexicons:
            continue
        terms = lexicons[lexicon_id].setdefault("terms", [])
        for term in [*(spec_terms.get("id") or []), *(spec_terms.get("en") or [])]:
            term = str(term).strip()
            if term and term not in terms:
                terms.append(term)

    ordered = list(rules.values())
    for rule in ordered:
        rule.status = rule.date_status(at)
        rule.text_reason_ids = [
            r for r in rule.confirm_reason_ids if (reasons.get(r) or {}).get("requiresText")
        ]

    fp_source = {
        "packs": sorted((p.pack_id, p.version, p.fingerprint) for p in chosen),
        "unresolved": sorted(p["packId"] for p in packs if not p["resolved"]),
        "banned": _banned_hash(spec.banned_groups),
        "date": at.isoformat(),
    }
    fingerprint = hashlib.sha256(json.dumps(fp_source, sort_keys=True).encode("utf-8")).hexdigest()[
        :16
    ]
    unselected: set[str] = set()
    for pack_id in store.platform_packs():
        if pack_id in ids:
            continue
        latest = store.latest(pack_id)
        if latest is not None:
            unselected.update(r["id"] for r in latest.body.get("rules") or [])
    return ResolvedRuleSet(
        unselected_rule_ids=sorted(unselected - set(rules)),
        fingerprint=fingerprint,
        evaluation_date=at,
        packs=packs,
        rules=ordered,
        lexicons=lexicons,
        disclaimers=disclaimers,
        parameters=parameters,
        confirm_reasons=reasons,
        warnings=warnings,
        category=spec.category,
        channels=list(spec.channels),
    )
