"""Pack validation (T009): schema, evaluator params, ids, sources, dates, binding per layer,
tighten-only extensions, blocklist-flagged lexicons and em dash rejection.

`validate_pack(body)` checks one pack on its own; `validate_packs(bodies)` also checks the set (rule
id ownership, lexicon and reason references, extensions against lower layers). Errors are strings
prefixed with the publish error code (contracts/error-codes.md), naming pack, rule and field.
"""

from __future__ import annotations

import json
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

from app.rules.models import SEVERITY_RANK

CONTRACTS = Path(__file__).resolve().parents[4] / "contracts" / "rules"
EM_DASH = "\u2014"
LAYER_ORDER = {"global": 0, "category": 1, "tenant": 2, "brand": 3}
PLATFORM_LAYERS = frozenset({"global", "category"})
TEXT_EVALUATORS = frozenset({"lexicon"})


@lru_cache
def schema(name: str) -> dict[str, Any]:
    return json.loads((CONTRACTS / f"{name}.schema.json").read_text(encoding="utf-8"))


@lru_cache
def _validator(name: str) -> Draft202012Validator:
    return Draft202012Validator(schema(name), format_checker=FormatChecker())


@lru_cache
def _evaluator_validator(evaluator: str) -> Draft202012Validator | None:
    defs = schema("rules-evaluators.v1")["$defs"]
    if evaluator not in defs:
        return None
    return Draft202012Validator(defs[evaluator], format_checker=FormatChecker())


def evaluator_ids() -> list[str]:
    return sorted(schema("rules-evaluators.v1")["$defs"])


def _d(value: Any) -> date | None:
    if value is None:
        return None
    return value if isinstance(value, date) else date.fromisoformat(str(value))


def _walk_strings(node: Any):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from _walk_strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk_strings(value)


def jsonable(body: dict[str, Any]) -> dict[str, Any]:
    """YAML dates to ISO strings so the body is plain JSON (schema `format: date`)."""
    return json.loads(json.dumps(body, default=lambda v: v.isoformat()))


def validate_pack(body: dict[str, Any]) -> list[str]:
    body = jsonable(body)
    pack_id = body.get("packId", "?")
    errors = [
        f"RULES_PACK_INVALID {pack_id} {'/'.join(str(p) for p in e.absolute_path)}: {e.message}"
        for e in _validator("rules-pack.v1").iter_errors(body)
    ]
    if errors:
        return errors
    if any(EM_DASH in s for s in _walk_strings(body)):
        errors.append(f"RULES_PACK_INVALID {pack_id}: em dash is not allowed")
    layer = body["layer"]
    binding = body.get("binding") or {}
    if layer in ("tenant", "brand") and not binding.get("tenantId"):
        errors.append(f"RULES_PACK_INVALID {pack_id} binding: tenantId required for {layer}")
    if layer == "brand" and not binding.get("brandId"):
        errors.append(f"RULES_PACK_INVALID {pack_id} binding: brandId required for brand")
    if layer in PLATFORM_LAYERS and binding:
        errors.append(f"RULES_PACK_INVALID {pack_id} binding: not allowed for {layer} packs")
    if layer == "tenant" and binding.get("tenantId"):
        if pack_id != f"tenant/{binding['tenantId']}":
            errors.append(f"RULES_PACK_INVALID {pack_id}: tenant pack id must be tenant/<tenantId>")
    if layer not in PLATFORM_LAYERS and body.get("disclaimers"):
        errors.append(f"RULES_PACK_INVALID {pack_id}: only platform packs define disclaimers")
    if layer == "global" and body.get("ruleExtensions"):
        errors.append(f"RULES_PACK_INVALID {pack_id}: global packs cannot extend rules")
    if body.get("kind") == "slop_definition":
        if body.get("rules") or not body.get("slopDefinitionRef"):
            errors.append(f"RULES_PACK_INVALID {pack_id}: slop_definition needs a ref, no rules")
    start, end = _d(body["effectiveFrom"]), _d(body.get("effectiveTo"))
    if end is not None and end < start:
        errors.append(f"RULES_PACK_INVALID {pack_id}: effectiveTo before effectiveFrom")
    source_ids = {s["id"] for s in body["sources"]}
    if len(source_ids) != len(body["sources"]):
        errors.append(f"RULES_PACK_INVALID {pack_id}: duplicate source id")
    for key, param in (body.get("parameters") or {}).items():
        if param.get("sourceId") and param["sourceId"] not in source_ids:
            errors.append(f"RULES_PACK_INVALID {pack_id} parameters.{key}: unknown source id")
        p_start, p_end = _d(param.get("effectiveFrom")), _d(param.get("effectiveTo"))
        if p_start and p_end and p_end < p_start:
            errors.append(f"RULES_PACK_INVALID {pack_id} parameters.{key}: dates not ordered")
    lexicon_ids = [lx["id"] for lx in body.get("lexicons") or []]
    if len(set(lexicon_ids)) != len(lexicon_ids):
        errors.append(f"RULES_PACK_INVALID {pack_id}: duplicate lexicon id")
    for lx in body.get("lexicons") or []:
        if lx.get("blocklist", "none") != "none" and lx.get("exceptions"):
            errors.append(
                f"RULES_BLOCKLIST_NOT_ALLOWED {pack_id} lexicon {lx['id']}: has exceptions"
            )
    rule_ids = [r["id"] for r in body["rules"]]
    if len(set(rule_ids)) != len(rule_ids):
        errors.append(f"RULES_PACK_INVALID {pack_id}: duplicate rule id")
    for rule in body["rules"]:
        errors.extend(_rule_errors(pack_id, rule, source_ids))
    return errors


def _rule_errors(pack_id: str, rule: dict[str, Any], source_ids: set[str]) -> list[str]:
    where = f"{pack_id} {rule['id']}"
    errors: list[str] = []
    for sid in rule["sourceIds"]:
        if sid not in source_ids:
            errors.append(f"RULES_PACK_INVALID {where} sourceIds: unknown source {sid}")
    validator = _evaluator_validator(rule["evaluator"])
    if validator is None:
        errors.append(f"RULES_PACK_INVALID {where} evaluator: unknown {rule['evaluator']}")
    else:
        errors.extend(
            f"RULES_PACK_INVALID {where} params: {e.message}"
            for e in validator.iter_errors(rule["params"])
        )
    secondary = rule.get("secondaryEvaluator")
    if secondary:
        if rule.get("secondaryParams") is None:
            errors.append(f"RULES_PACK_INVALID {where} secondaryParams: required")
        else:
            sv = _evaluator_validator(secondary)
            assert sv is not None
            errors.extend(
                f"RULES_PACK_INVALID {where} secondaryParams: {e.message}"
                for e in sv.iter_errors(rule["secondaryParams"])
            )
    start, end = _d(rule["effectiveFrom"]), _d(rule.get("effectiveTo"))
    if end is not None and end < start:
        errors.append(f"RULES_PACK_INVALID {where}: effectiveTo before effectiveFrom")
    if rule.get("confirmReasonIds") and rule["severity"] != "MAJOR":
        errors.append(f"RULES_PACK_INVALID {where} confirmReasonIds: MAJOR rules only")
    return errors


def _lower_layer_rules(bodies: list[dict[str, Any]], layer: str) -> dict[str, dict[str, Any]]:
    rank = LAYER_ORDER[layer]
    return {
        r["id"]: r
        for b in bodies
        if LAYER_ORDER[b["layer"]] < rank or (b["layer"] == "category" and layer == "category")
        for r in b["rules"]
    }


def extension_errors(ext: dict[str, Any], base: dict[str, Any] | None, pack_id: str) -> list[str]:
    """Tighten-only check of one ruleExtension against the rule it extends."""
    where = f"{pack_id} ruleExtensions {ext['ruleId']}"
    if base is None:
        return [f"RULES_PACK_INVALID {where}: no lower-layer rule with this id"]
    errors: list[str] = []
    raise_to = ext.get("raiseSeverityTo")
    if raise_to and SEVERITY_RANK[raise_to] < SEVERITY_RANK[base["severity"]]:
        errors.append(f"RULES_PACK_WEAKENING {where}: lowers severity")
    if ext.get("addTerms") and base["evaluator"] not in TEXT_EVALUATORS:
        errors.append(f"RULES_PACK_INVALID {where}: addTerms needs a lexicon rule")
    widen = ext.get("widenConditions") or {}
    current = base.get("conditions") or {}
    for key, values in widen.items():
        if key not in current:
            errors.append(f"RULES_PACK_WEAKENING {where}: narrows {key} (not set on the rule)")
        elif not set(current[key]) <= set(values or []):
            errors.append(f"RULES_PACK_WEAKENING {where}: removes values from {key}")
    return errors


def validate_packs(bodies: list[dict[str, Any]]) -> list[str]:
    """Every pack plus the set checks over the latest version of each pack id."""
    bodies = [jsonable(b) for b in bodies]
    errors: list[str] = []
    latest: dict[str, dict[str, Any]] = {}
    for body in bodies:
        errors.extend(validate_pack(body))
        current = latest.get(body.get("packId", ""))
        if current is None or body.get("version", 0) > current.get("version", 0):
            latest[body.get("packId", "")] = body
    if errors:
        return errors
    packs = list(latest.values())
    owner: dict[str, str] = {}
    lexicons: set[str] = set()
    reasons: set[str] = set()
    disclaimers: set[str] = set()
    for body in packs:
        lexicons.update(lx["id"] for lx in body.get("lexicons") or [])
        reasons.update(r["id"] for r in body.get("confirmReasons") or [])
        disclaimers.update(d["id"] for d in body.get("disclaimers") or [])
        for rule in body["rules"]:
            if rule["id"] in owner:
                errors.append(
                    f"RULES_PACK_ID_COLLISION {body['packId']} {rule['id']}: "
                    f"owned by {owner[rule['id']]}"
                )
            owner[rule["id"]] = body["packId"]
    blocklisted = {
        lx["id"]
        for body in packs
        for lx in body.get("lexicons") or []
        if lx.get("blocklist", "none") != "none"
    }
    for body in packs:
        for rule in body["rules"]:
            where = f"{body['packId']} {rule['id']}"
            params = rule["params"]
            if rule["evaluator"] == "lexicon":
                for lid in params.get("lexiconIds", []):
                    if lid not in lexicons:
                        errors.append(f"RULES_PACK_INVALID {where}: unknown lexicon {lid}")
                    if lid in blocklisted and params.get("unless", "none") != "none":
                        errors.append(
                            f"RULES_BLOCKLIST_NOT_ALLOWED {where}: {lid} used with unless"
                        )
            if rule["evaluator"] == "required_disclaimer":
                for item in params.get("items", []):
                    if item["disclaimerId"] not in disclaimers:
                        errors.append(
                            f"RULES_PACK_INVALID {where}: unknown disclaimer {item['disclaimerId']}"
                        )
            for rid in rule.get("confirmReasonIds") or []:
                if rid not in reasons:
                    errors.append(f"RULES_PACK_INVALID {where}: unknown confirm reason {rid}")
        for ext in body.get("ruleExtensions") or []:
            base = _lower_layer_rules(packs, body["layer"]).get(ext["ruleId"])
            if base is not None and owner.get(ext["ruleId"]) == body["packId"]:
                base = None
            errors.extend(extension_errors(ext, base, body["packId"]))
    return errors
