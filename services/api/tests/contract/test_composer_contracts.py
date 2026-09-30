"""T012: 009 composer contracts: schemas are valid and flat, examples validate, the Composer
configuration files validate against their frozen schemas and reference known rule ids, every
pack layout class has a standard template, and the 007 composed-asset-input example validates
once 007's schema is present."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

REPO = Path(__file__).resolve().parents[4]
CONTRACTS = REPO / "contracts"
CONFIG = REPO / "services" / "api" / "config"
SCHEMAS = sorted((CONTRACTS / "composer").glob("*.schema.json")) + sorted(
    (CONTRACTS / "channels").glob("*.schema.json")
)
EXAMPLES = {
    CONTRACTS / "composer/examples/listing-pack.json": "composer/listing-pack.v1.schema.json",
    CONTRACTS / "channels/examples/validate-channel-spec.request.json": (
        "channels/validate-channel-spec.request.v1.schema.json"
    ),
    CONTRACTS / "channels/examples/validate-channel-spec.response.json": (
        "channels/validate-channel-spec.response.v1.schema.json"
    ),
}
CMP_IDS = {
    "CMP-TXT-01",
    "CMP-TXT-02",
    "CMP-TXT-03",
    "CMP-CON-01",
    "CMP-LOGO-01",
    "CMP-HAL-01",
    "CMP-FIX-01",
    "CMP-META-01",
}
RULE_ID = re.compile(r"^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$")


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("path", SCHEMAS, ids=lambda p: p.name)
def test_schema_valid_and_flat(path):
    Draft202012Validator.check_schema(_load(path))
    text = path.read_text(encoding="utf-8")
    for word in ("anyOf", "oneOf", "allOf"):
        assert f'"{word}"' not in text


@pytest.mark.parametrize("example", list(EXAMPLES), ids=lambda p: p.name)
def test_examples_validate(example):
    schema = _load(CONTRACTS / EXAMPLES[example])
    errors = [e.message for e in Draft202012Validator(schema).iter_errors(_load(example))]
    assert not errors, errors


def test_mcp_tool_schema_flat():
    path = CONTRACTS / "mcp" / "validate_channel_spec.json"
    text = path.read_text(encoding="utf-8")
    for word in ("anyOf", "oneOf", "allOf"):
        assert f'"{word}"' not in text


def test_post_fix_ops_config():
    schema = _load(CONTRACTS / "composer/post-fix-ops.v1.schema.json")
    data = yaml.safe_load((CONFIG / "post_fix_ops.yaml").read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(data)
    catalog = yaml.safe_load((CONFIG / "channel_packs.yaml").read_text(encoding="utf-8"))
    ch_ids = {c["ruleId"] for c in catalog["checks"]}
    seen: set[str] = set()
    for op in data["ops"]:
        for rule_id in op["ruleIds"]:
            assert RULE_ID.match(rule_id), rule_id
            assert rule_id not in seen, f"{rule_id} mapped twice"
            seen.add(rule_id)
            if rule_id.startswith("CH-"):
                assert rule_id in ch_ids
            if rule_id.startswith("CMP-"):
                assert rule_id in CMP_IDS


def test_layout_templates_cover_every_pack():
    schema = _load(CONTRACTS / "composer/composer-layouts.v1.schema.json")
    data = yaml.safe_load((CONFIG / "composer_layouts.yaml").read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(data)
    standard = {t["layoutClass"] for t in data["templates"] if t["variant"] == "standard"}
    catalog = yaml.safe_load((CONFIG / "channel_packs.yaml").read_text(encoding="utf-8"))
    used = {p["layoutClass"] for p in catalog["packs"] if p["overlaysAllowed"]}
    assert used <= standard | {"square"}
    for template in data["templates"]:
        for slot in template["slots"]:
            x, y, w, h = slot["box"]
            assert 0 <= x and 0 <= y and x + w <= 1.0001 and y + h <= 1.0001, slot
            if slot["role"] in ("disclaimer", "registration", "ai_label"):
                assert slot["optional"] is False


def test_composed_asset_input_example_against_007():
    schema_path = CONTRACTS / "guardian" / "composed-asset-input.v1.schema.json"
    if not schema_path.exists():
        pytest.skip("007 composed-asset-input.v1 not merged yet")
    example = _load(CONTRACTS / "guardian/examples/composed-asset-input.ig_feed_4x5.json")
    Draft202012Validator(_load(schema_path)).validate(example)


def test_event_examples_for_composer():
    schema = _load(CONTRACTS / "events/run-event.v1.schema.json")
    for name in ("composer.asset_ready.json", "composer.completed.json"):
        Draft202012Validator(schema).validate(_load(CONTRACTS / "events/examples" / name))


def test_campaign_result_accepts_composed_asset_ids():
    """009 composed asset ids (`ca-<ulid>`) are valid `campaign-result.v1` composedAssetIds."""
    schema = _load(CONTRACTS / "campaign/campaign-result.v1.schema.json")
    example = _load(CONTRACTS / "events/examples/run.succeeded.campaign.json")["data"]["result"]
    ok = {**example, "composition": "done", "composedAssetIds": ["ca-01JR8Z1Q2W3E4R5T6Y"]}
    assert not list(Draft202012Validator(schema).iter_errors(ok))
    bad = {**ok, "composedAssetIds": ["x-01JR8Z1Q2W3E4R5T6Y"]}
    assert list(Draft202012Validator(schema).iter_errors(bad))
