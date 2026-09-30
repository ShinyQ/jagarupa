"""T023: 015 voice contracts are valid, flat and consistent with the api (schemas, examples,
strict brief mapping, merged CampaignBrief, voice.yaml, audit actions, error codes, OpenAPI)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from app.campaign.models import CampaignBrief, Occasion
from app.core.errors import ERROR_STATUS
from app.tenancy.audit import AUDIT_ACTIONS
from app.voice.config import load_voice_config
from app.voice.models import BriefMapping

REPO = Path(__file__).resolve().parents[4]
VOICE = REPO / "contracts" / "voice"
SPEC = REPO / "specs" / "015-voice-brief" / "contracts"
BRIEF_SCHEMA = REPO / "contracts" / "campaign" / "campaign-brief.v1.schema.json"
SCHEMAS = ["voice-brief.v1", "brief-mapping.v1", "voice-options.v1", "voice-consent.v1",
           "voice-config.v1"]
EXAMPLES = {
    "voice-brief.mapped.example.json": "voice-brief.v1",
    "brief-mapping.demo.example.json": "brief-mapping.v1",
    "voice-options.demo.example.json": "voice-options.v1",
    "voice-config.example.json": "voice-config.v1",
}
VOICE_CODES = [
    "VOICE_DISABLED", "VOICE_CONSENT_REQUIRED", "VOICE_CONSENT_VERSION", "VOICE_LIMIT_REACHED",
    "VOICE_FORMAT_UNSUPPORTED", "VOICE_TOO_LARGE", "VOICE_TOO_SHORT", "VOICE_TOO_LONG",
    "VOICE_NO_SPEECH", "SPEECH_UNAVAILABLE", "VOICE_SAMPLE_FORBIDDEN", "VOICE_BRIEF_STATE",
    "VOICE_MAPPING_FAILED", "VOICE_BRIEF_UNCONFIRMED", "VOICE_BRIEF_USED",
]
OPERATIONS = {
    "getVoiceOptions", "acceptVoiceConsent", "withdrawVoiceConsent", "createVoiceBrief",
    "getCurrentVoiceBrief", "getVoiceBrief", "discardVoiceBrief", "acceptVoiceTranscript",
    "mapVoiceBrief", "confirmVoiceBriefFields",
}


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def validator(schema: dict) -> Draft202012Validator:
    return Draft202012Validator(schema, format_checker=FormatChecker())


@pytest.mark.parametrize("name", SCHEMAS)
def test_schema_valid_and_matches_spec(name):
    schema = load(VOICE / f"{name}.schema.json")
    Draft202012Validator.check_schema(schema)
    assert schema == load(SPEC / f"{name}.schema.json")


@pytest.mark.parametrize("example,name", sorted(EXAMPLES.items()))
def test_examples_validate(example, name):
    validator(load(VOICE / f"{name}.schema.json")).validate(load(VOICE / "examples" / example))


@pytest.mark.parametrize("path", sorted(VOICE.rglob("*.json")), ids=lambda p: p.name)
def test_flat_and_no_identity_fields(path):
    text = path.read_text(encoding="utf-8")
    for word in ("anyOf", "oneOf", "allOf"):
        assert f'"{word}"' not in text
    if "examples" not in path.parts and "audit" not in path.name:
        assert '"tenantId"' not in text and '"userId"' not in text


def _strict(node: Any, where: str = "$") -> None:
    if isinstance(node, dict):
        if node.get("type") == "object" and "properties" in node:
            assert node.get("additionalProperties") is False, where
            assert set(node.get("required", [])) == set(node["properties"]), where
        for key, value in node.items():
            _strict(value, f"{where}.{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            _strict(value, f"{where}[{i}]")


def test_brief_mapping_is_strict():
    _strict(load(VOICE / "brief-mapping.v1.schema.json"))


def test_brief_mapping_pydantic_compatible():
    schema = load(VOICE / "brief-mapping.v1.schema.json")
    model = BriefMapping.model_json_schema()
    assert set(model["properties"]) == set(schema["properties"])
    assert set(model["required"]) == set(schema["required"])
    BriefMapping.model_validate(load(VOICE / "examples" / "brief-mapping.demo.example.json"))


def test_brief_mapping_occasions_cover_campaign_brief():
    schema = load(VOICE / "brief-mapping.v1.schema.json")
    mapped = set(schema["properties"]["occasion"]["properties"]["value"]["enum"])
    brief = set(load(BRIEF_SCHEMA)["properties"]["occasion"]["enum"])
    assert "" in mapped and brief <= mapped
    assert set(Occasion.__args__) == brief


def test_merged_campaign_brief_and_examples():
    schema = load(BRIEF_SCHEMA)
    assert schema["properties"]["voiceBriefId"]["pattern"] == "^vb-[0-9A-Za-z]{10,40}$"
    for example in sorted((REPO / "contracts" / "campaign" / "examples").glob("campaign-brief.*")):
        validator(schema).validate(load(example))
        CampaignBrief.model_validate(load(example))


def test_proposed_brief_is_a_partial_campaign_brief():
    from app.api.v1.schemas import CampaignBriefDraft

    view = load(VOICE / "examples" / "voice-brief.mapped.example.json")
    CampaignBriefDraft.model_validate(view["mapping"]["proposedBrief"])


def test_voice_yaml_validates_and_matches_container_ttl():
    config = load_voice_config()
    assert config.draft_ttl_seconds == 86400
    bicep = (REPO / "infra" / "modules" / "app" / "cosmos.bicep").read_text(encoding="utf-8")
    assert re.search(r"voice_briefs[\s\S]{0,400}86400", bicep), "voice_briefs TTL in Bicep"


def test_audit_actions_and_error_codes():
    patch = load(VOICE / "audit-entry.voice.v1.schema.json")
    assert set(patch["actionsAdded"]) <= AUDIT_ACTIONS
    messages = {lang: load(REPO / "messages" / f"{lang}.json") for lang in ("id", "en")}
    for code in VOICE_CODES:
        assert code in ERROR_STATUS
        for lang, data in messages.items():
            assert code in data["errors"], f"errors.{code} missing in {lang}"


def test_openapi_has_voice_operations():
    from scripts.export_openapi import build_spec

    spec = build_spec()
    ops = {
        op.get("operationId")
        for path in spec["paths"].values()
        for op in path.values()
        if isinstance(op, dict)
    }
    assert OPERATIONS <= ops
