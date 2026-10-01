"""T010 (008): rules contracts are valid 2020-12 schemas equal to the frozen spec copies, flat,
their examples validate, the LLM judgment schema passes the strict structured-output lint, the
merged brief and event schemas accept the 008 examples, every pack file validates, every evaluator
has an implementation, the generated blocklist section equals the packs, the selection agrees
with the 004 category mapping, and engine outputs validate against the schemas."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import yaml
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from app.rules import models as m
from app.rules.evaluators.registry import REGISTRY
from app.rules.publish import BLOCKLIST_FILE, blocklist_in_sync, blocklist_terms
from app.rules.selection import load_selection
from app.rules.store import local_pack_bodies
from app.rules.validate import evaluator_ids, validate_packs

REPO = Path(__file__).resolve().parents[4]
RULES = REPO / "contracts" / "rules"
SPEC = REPO / "specs" / "008-rules-packs-compliance" / "contracts"
CAMPAIGN = REPO / "contracts" / "campaign"
EVENTS = REPO / "contracts" / "events"
SCHEMA_NAMES = sorted(p.name.removesuffix(".schema.json") for p in RULES.glob("*.schema.json"))
EXAMPLES = {
    "copy-rules.umkm.example.json": "copy-rules.v1",
    "playbook-ask-request.example.json": "playbook-ask-request.v1",
    "playbook-guidance.umkm.example.json": "playbook-guidance.v1",
    "resolved-rules.umkm.example.json": "resolved-rules.v1",
    "rule-confirmation.example.json": "rule-confirmation.v1",
    "rules-pack.reg-halal-id.example.json": "rules-pack.v1",
    "rules-pack.tenant-umkm.example.json": "rules-pack.v1",
}


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _registry() -> Registry:
    resources = [
        (p.name, Resource.from_contents(_load(p))) for p in RULES.glob("*.schema.json")
    ] + [(_load(p)["$id"], Resource.from_contents(_load(p))) for p in RULES.glob("*.schema.json")]
    return Registry().with_resources(resources)


def validator(name: str) -> Draft202012Validator:
    return Draft202012Validator(
        _load(RULES / f"{name}.schema.json"), registry=_registry(), format_checker=FormatChecker()
    )


def errors(name: str, instance: Any) -> list[str]:
    return [f"{list(e.absolute_path)}: {e.message}" for e in validator(name).iter_errors(instance)]


@pytest.mark.parametrize("name", SCHEMA_NAMES)
def test_schema_valid_and_equal_to_spec(name):
    schema = _load(RULES / f"{name}.schema.json")
    Draft202012Validator.check_schema(schema)
    assert schema == _load(SPEC / f"{name}.schema.json")


@pytest.mark.parametrize("path", sorted(RULES.rglob("*.json")), ids=lambda p: p.name)
def test_flat_no_combinators(path):
    text = path.read_text(encoding="utf-8")
    for word in ("anyOf", "oneOf", "allOf"):
        assert f'"{word}"' not in text


@pytest.mark.parametrize(("example", "name"), sorted(EXAMPLES.items()))
def test_examples_validate(example, name):
    instance = _load(RULES / "examples" / example)
    assert instance == _load(SPEC / "examples" / example)
    assert not errors(name, instance)


def test_ask_event_examples_validate():
    events = _load(RULES / "examples" / "playbook-ask-events.example.json")
    for event in events:
        assert not errors("playbook-ask-event.v1", event), event


def _strict(node: dict[str, Any], path: str = "$") -> list[str]:
    out: list[str] = []
    if node.get("type") == "object":
        props = node.get("properties") or {}
        if node.get("additionalProperties") is not False:
            out.append(f"{path}: additionalProperties must be false")
        if set(node.get("required") or []) != set(props):
            out.append(f"{path}: every property must be required")
        for key, value in props.items():
            out.extend(_strict(value, f"{path}.{key}"))
    if node.get("type") == "array" and isinstance(node.get("items"), dict):
        out.extend(_strict(node["items"], f"{path}[]"))
    return out


def test_llm_judgment_schema_is_strict():
    assert _strict(_load(RULES / "rules-llm-judgment.v1.schema.json")) == []


def test_merged_brief_schema():
    schema = _load(CAMPAIGN / "campaign-brief.v1.schema.json")
    patch = _load(SPEC / "campaign-brief.v1.patch.json")
    assert schema["properties"]["majorConfirmations"] == patch["properties"]["majorConfirmations"]
    brief_validator = Draft202012Validator(schema, format_checker=FormatChecker())
    for path in sorted((CAMPAIGN / "examples").glob("campaign-brief.*.json")):
        assert not list(brief_validator.iter_errors(_load(path))), path.name
    example = _load(CAMPAIGN / "examples" / "campaign-brief.major-confirmation.json")
    from app.campaign.models import CampaignBrief

    parsed = CampaignBrief.model_validate(example)
    assert parsed.majorConfirmations and parsed.majorConfirmations[1].reasonId == "other"
    bad = {**example, "majorConfirmations": [{"ruleId": "HAL-05", "reasonId": "other"}]}
    assert list(brief_validator.iter_errors(bad))


def test_merged_event_schema():
    schema = _load(EVENTS / "run-event.v1.schema.json")
    patch = _load(SPEC / "run-event.rules.patch.json")
    assert "rules.resolved" in schema["properties"]["type"]["enum"]
    assert schema["$defs"]["rulesResolved"] == patch["$defs"]["rulesResolved"]
    events = Draft202012Validator(schema, format_checker=FormatChecker())
    example = _load(EVENTS / "examples" / "rules.resolved.json")
    assert example == _load(SPEC / "examples" / "rules.resolved.event.json")
    assert not list(events.iter_errors(example))
    bad = json.loads(json.dumps(example))
    bad["data"]["ruleText"] = "no"
    assert list(events.iter_errors(bad))


def test_every_pack_file_validates():
    bodies = local_pack_bodies()
    assert bodies, "rules_packs/ has no packs"
    assert validate_packs(bodies) == []
    for body in bodies:
        m.Pack.model_validate(body)


def test_every_evaluator_has_an_implementation():
    assert sorted(REGISTRY) == evaluator_ids()


def test_generated_blocklist_section_equals_packs():
    bodies = local_pack_bodies()
    assert blocklist_terms(bodies), "no blocklist-flagged lexicon"
    assert blocklist_in_sync(bodies, BLOCKLIST_FILE)


def test_selection_agrees_with_004_category_mapping():
    selection = load_selection()
    mapping = yaml.safe_load(
        (REPO / "services" / "api" / "config" / "brand" / "category_packs.yaml").read_text()
    )
    assert set(selection.categories) == set(mapping["categories"])
    for category, spec in mapping["categories"].items():
        assert list(selection.categories[category]) == [p["packId"] for p in spec["packs"]]
    assert {p["packId"] for p in mapping["globalPacks"]} <= set(selection.global_packs)
    packs = {b["packId"] for b in local_pack_bodies()}
    wanted = set(selection.global_packs) | {p for v in selection.categories.values() for p in v}
    assert wanted <= packs


@pytest.mark.parametrize(
    ("model", "name", "defs"),
    [
        (m.Pack, "rules-pack.v1", None),
        (m.Finding, "rule-finding.v1", None),
        (m.CopyRulesDoc, "copy-rules.v1", None),
        (m.RequiredDisclaimer, "copy-rules.v1", "requiredDisclaimer"),
        (m.Directive, "copy-rules.v1", "directive"),
        (m.RuleResult, "copy-rules.v1", "ruleResult"),
        (m.VisionRule, "copy-rules.v1", "visionRule"),
        (m.Rule, "rules-pack.v1", "rule"),
        (m.Lexicon, "rules-pack.v1", "lexicon"),
        (m.Disclaimer, "rules-pack.v1", "disclaimer"),
        (m.Confirmation, "rule-confirmation.v1", None),
        (m.LlmJudgment, "rules-llm-judgment.v1", None),
    ],
)
def test_models_match_schema_fields(model, name, defs):
    schema = _load(RULES / f"{name}.schema.json")
    node = schema["$defs"][defs] if defs else schema
    fields = {f.alias or k for k, f in model.model_fields.items()}
    assert fields == set(node["properties"]), (model.__name__, fields ^ set(node["properties"]))
    assert model.model_config.get("extra") == "forbid"


async def test_engine_outputs_validate():
    """Pre-check findings, copy-rules documents, the resolved summary, the snapshot event and
    the pinned rule set all match their frozen shapes (UMKM hero brief on the real packs)."""
    from app.campaign.hooks.base import BrandContext
    from app.campaign.models import CampaignBrief, CopyPack, CopyVariant
    from app.rules.hook_impl import RulesHookImpl
    from tests.rules.doubles import store_for

    hook = RulesHookImpl(store_for())
    ctx = SimpleNamespace(tenant_id="t-umkm-busari")
    brand = BrandContext(
        brand_id="b-01JAGARUPABRAND0001",
        kit_version=1,
        source="auto_brand_kit",
        register="santai_umkm",
        presets=[],
        category="makanan_olahan",
        rules_packs=[{"packId": "channel/shopee-id", "version": 1, "scope": "channel"}],
        product={
            "skuClusterId": "sku-busarikeripik01",
            "halal": {"status": "valid", "expiresAt": "2027-12-31"},
            "registrations": [{"type": "PIRT", "number": "206320101234567"}],
        },
        profile={"halalAnswer": "sudah_halal"},
    )
    brief = CampaignBrief.model_validate(
        {
            "schemaVersion": 1,
            "productSkuClusterId": "sku-busarikeripik01",
            "goal": "promo",
            "promo": {"type": "percent_discount", "percent": 20},
            "channels": ["ig_feed_4x5", "shopee_main"],
            "languages": ["id", "en"],
            "claims": ["bikin langsing", "tinggi serat", "terbaik"],
            "showHalalMark": True,
            "showRegistration": "PIRT",
        }
    )
    findings = await hook.precheck(ctx, brief, brand)
    assert {f.severity for f in findings} >= {"BLOCKER", "MAJOR", "MINOR", "INFO"}
    for f in findings:
        assert not errors("rule-finding.v1", f.model_dump(exclude_none=True)), f.ruleId
    rules = await hook.resolve(ctx, brand, brief)
    assert not errors("resolved-rules.v1", rules.summary)
    event_def = _load(EVENTS / "run-event.v1.schema.json")["$defs"]["rulesResolved"]
    assert not list(Draft202012Validator(event_def).iter_errors(rules.event_data()))
    copy = CopyPack(
        id="cc-01JAGARUPACOPY00001",
        runId="r-01JAGARUPARUN00001",
        languages={
            "id": CopyVariant(headline="Paling renyah", caption="Gratis ongkir kak", cta="Pesan"),
            "en": CopyVariant(headline="Crispy", caption="Order now", cta="Buy"),
        },
    )
    result = await hook.copy_checks(ctx, copy, brief, brand)
    assert not errors("copy-rules.v1", result.document)
    m.CopyRulesDoc.model_validate(result.document)
    texts = {d["lang"]: d["text"] for d in result.required_disclaimers}
    assert texts == {"id": "Dibuat dengan AI", "en": "Made with AI"}
    assert result.required_disclaimers[0]["channels"] == ["ig_feed_4x5"]
    kinds = {d["type"] for d in result.directives}
    assert kinds == {"halal_mark", "registration_text", "ai_label"}
    registration = next(d for d in result.directives if d["type"] == "registration_text")
    assert registration["text"] == "P-IRT No. 206320101234567"
    assert result.vision_rules and result.generation_constraints
    statuses = {r["ruleId"]: r for r in result.rule_results}
    # uupk-id@2 (016): UUPK-01 is deterministic first (lexicon misleading_guarantee); its
    # llm_text pass is the secondary evaluator, so the rule reports the lexicon result.
    assert statuses["UUPK-01"] == {"ruleId": "UUPK-01", "status": "pass"}
    assert statuses["MKT-ALL-04"]["status"] == "delegated"
    final = await hook.text_checks(ctx, {"ocr": "Keripik Bu Sari"}, brief, brand, "final")
    assert not errors("copy-rules.v1", final.document)
    assert {f["ruleId"] for f in final.rule_findings} >= {"AI-01"}
    snapshot = rules.snapshot_doc("r-01JAGARUPARUN00001")
    assert snapshot["id"] == "rrs-r-01JAGARUPARUN00001"
    assert len(json.dumps(snapshot)) < 200_000
