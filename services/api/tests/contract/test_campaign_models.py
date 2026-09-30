"""T010 (006): pydantic models in app.campaign.models mirror contracts/campaign/*.json. Examples
parse through the models, dumps validate against the JSON schema and the field sets match."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from pydantic import BaseModel, ValidationError

from app.campaign import models as m
from app.runs.models import CreateRunRequest

REPO = Path(__file__).resolve().parents[4]
CAMPAIGN = REPO / "contracts" / "campaign"
EVENTS = REPO / "contracts" / "events" / "examples"

CONTRACT_MODELS: dict[str, type[BaseModel]] = {
    "campaign-brief.v1": m.CampaignBrief,
    "structured-brief.v1": m.StructuredBrief,
    "shot-spec.v1": m.ShotSpec,
    "guardian-verdict.v1": m.GuardianVerdict,
    "campaign-result.v1": m.CampaignResult,
    "campaign-replay.v1": m.CampaignReplayChunk,
}


def _schema(name: str) -> dict:
    return json.loads((CAMPAIGN / f"{name}.schema.json").read_text(encoding="utf-8"))


def _example(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _json_fields(model: type[BaseModel]) -> set[str]:
    return {field.alias or name for name, field in model.model_fields.items()}


def _assert_roundtrip(model: type[BaseModel], schema_name: str, instance: dict) -> None:
    parsed = model.model_validate(instance)
    dumped = parsed.model_dump(mode="json", by_alias=True, exclude_none=True)
    validator = Draft202012Validator(_schema(schema_name), format_checker=FormatChecker())
    errors = [e.message for e in validator.iter_errors(dumped)]
    assert not errors, errors


def _nested_pairs(schema: dict, model: type[BaseModel], path: str = ""):
    """Yield (path, schema object, model) for each nested object property backed by a model."""
    yield path or "<root>", schema, model
    for name, field in model.model_fields.items():
        key = field.alias or name
        prop = schema.get("properties", {}).get(key)
        if prop is None:
            continue
        target = prop.get("items", prop) if prop.get("type") == "array" else prop
        if target.get("type") != "object" or "properties" not in target:
            continue
        annotation = field.annotation
        sub = next(
            (
                a
                for a in _flatten_types(annotation)
                if isinstance(a, type) and issubclass(a, BaseModel)
            ),
            None,
        )
        if sub is not None:
            yield from _nested_pairs(target, sub, f"{path}.{key}" if path else key)


def _flatten_types(annotation):
    args = getattr(annotation, "__args__", None)
    if not args:
        return [annotation]
    out = []
    for arg in args:
        out.extend(_flatten_types(arg))
    return out


@pytest.mark.parametrize("name", sorted(CONTRACT_MODELS))
def test_field_sets_and_required_match(name):
    model = CONTRACT_MODELS[name]
    for where, schema, sub in _nested_pairs(_schema(name), model):
        assert _json_fields(sub) == set(schema["properties"]), f"{name} {where}"
        required = {
            field.alias or key for key, field in sub.model_fields.items() if field.is_required()
        }
        assert required == set(schema.get("required", [])), f"{name} {where} required"
        assert sub.model_config.get("extra") == "forbid", f"{name} {where} extra"


@pytest.mark.parametrize(
    ("example", "name"),
    [
        ("campaign-brief.umkm.json", "campaign-brief.v1"),
        ("shot-spec.example.json", "shot-spec.v1"),
        ("guardian-verdict.example.json", "guardian-verdict.v1"),
    ],
)
def test_examples_roundtrip_through_models(example, name):
    _assert_roundtrip(CONTRACT_MODELS[name], name, _example(CAMPAIGN / "examples" / example))


def test_terminal_result_roundtrip():
    result = _example(EVENTS / "run.succeeded.campaign.json")["data"]["result"]
    _assert_roundtrip(m.CampaignResult, "campaign-result.v1", result)


def test_replay_chunk_roundtrip():
    chunk = {
        "schemaVersion": 1,
        "replayId": "rp-01JAGARUPAREPLAY001",
        "sourceRunId": "r-01JAGARUPARUN00006A",
        "label": "Demo Harbolnas",
        "chunk": 0,
        "events": [
            {"offsetMs": 0, "type": e["type"], "data": e["data"]}
            for e in (_example(p) for p in sorted(EVENTS.glob("*.json")))
        ],
    }
    _assert_roundtrip(m.CampaignReplayChunk, "campaign-replay.v1", chunk)


def test_structured_brief_register_alias_roundtrip():
    brief = {
        "schemaVersion": 1,
        "objective": "Jual keripik saat Harbolnas",
        "audience": "Mahasiswa dan pekerja muda",
        "keyMessage": "Pedas level 5, diskon 20 persen",
        "facts": ["pedas level 5", "250 gram"],
        "channels": ["shopee_gallery"],
        "languages": ["id"],
        "register": "santai_umkm",
        "risks": [{"kind": "claim", "field": "claims"}],
    }
    parsed = m.StructuredBrief.model_validate(brief)
    assert parsed.register_ == "santai_umkm"
    _assert_roundtrip(m.StructuredBrief, "structured-brief.v1", brief)


def test_models_reject_what_the_schema_rejects():
    brief = _example(CAMPAIGN / "examples" / "campaign-brief.umkm.json")
    for bad in (
        {**brief, "tenantId": "t-umkm-bravo"},
        {**brief, "channels": ["ig_feed", "ig_feed"]},
        {**brief, "languages": ["fr"]},
        {**brief, "goal": "sale"},
    ):
        with pytest.raises(ValidationError):
            m.CampaignBrief.model_validate(bad)


def test_create_run_request_by_kind():
    brief = _example(CAMPAIGN / "examples" / "campaign-brief.umkm.json")
    req = CreateRunRequest.model_validate({"kind": "campaign", "input": brief})
    assert isinstance(req.input, m.CampaignBrief)
    replay = CreateRunRequest.model_validate(
        {"kind": "campaign_replay", "input": {"replayId": "rp-01JAGARUPAREPLAY001"}}
    )
    assert isinstance(replay.input, m.CampaignReplayInput)
    with pytest.raises(ValidationError):
        CreateRunRequest.model_validate({"kind": "campaign", "input": {"replayId": "rp-x"}})
    with pytest.raises(ValidationError):
        CreateRunRequest.model_validate(
            {"kind": "campaign_replay", "input": {"replayId": "rp-01JAGARUPAREPLAY001", "x": 1}}
        )


def test_new_id_prefixes():
    assert m.new_id("candidate").startswith("cand-")
    assert m.new_id("cc-").startswith("cc-")
    for prefix, pattern in (
        ("cand-", m.CANDIDATE_ID_PATTERN),
        ("cc-", m.COPY_ID_PATTERN),
        ("cr-", m.RESULT_ID_PATTERN),
        ("rp-", m.REPLAY_ID_PATTERN),
    ):
        assert re.match(pattern, m.new_id(prefix))
