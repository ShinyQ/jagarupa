"""T010, T012 (007): Guardian contracts are valid 2020-12 schemas, flat, their examples validate,
the merged verdict and event schemas accept the 006 and 007 examples and reject wrong payloads,
the vision judgment schema is strict, the config YAML instances validate, and the pydantic models
mirror the contracts."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator, FormatChecker

from app.campaign.models import GuardianVerdict
from app.guardian import models as gm

REPO = Path(__file__).resolve().parents[4]
GUARDIAN = REPO / "contracts" / "guardian"
CAMPAIGN = REPO / "contracts" / "campaign"
EVENTS = REPO / "contracts" / "events"
CONFIG = REPO / "services" / "api" / "config"
SPEC = REPO / "specs" / "007-guardian-and-slop-detector" / "contracts"

SCHEMAS = [
    "vision-judgment.v1",
    "composed-asset-input.v1",
    "guardian-report.v1",
    "guardian-calibration.v1",
    "slop-detector.v1",
    "guardian-gates.v1",
]
EXAMPLES = {
    "vision-judgment.example.json": "vision-judgment.v1",
    "composed-asset-input.example.json": "composed-asset-input.v1",
    "guardian-calibration.example.json": "guardian-calibration.v1",
}
CONFIGS = {
    "slop_detector.yaml": "slop-detector.v1",
    "guardian_calibration.yaml": "guardian-calibration.v1",
    "guardian_gates.yaml": "guardian-gates.v1",
}
MODELS = {
    "vision-judgment.v1": gm.VisionJudgment,
    "composed-asset-input.v1": gm.ComposedAssetInput,
    "guardian-report.v1": gm.GuardianReport,
    "guardian-calibration.v1": gm.CalibrationFile,
    "slop-detector.v1": gm.SlopDefinition,
    "guardian-gates.v1": gm.GateCatalog,
}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def validator(schema: dict) -> Draft202012Validator:
    return Draft202012Validator(schema, format_checker=FormatChecker())


@pytest.mark.parametrize("name", SCHEMAS)
def test_schema_valid_flat_and_frozen(name):
    path = GUARDIAN / f"{name}.schema.json"
    schema = load(path)
    Draft202012Validator.check_schema(schema)
    text = path.read_text(encoding="utf-8")
    for word in ("anyOf", "oneOf", "allOf"):
        assert f'"{word}"' not in text
    assert schema == load(SPEC / f"{name}.schema.json")


@pytest.mark.parametrize(("example", "name"), sorted(EXAMPLES.items()))
def test_examples_validate_and_parse(example, name):
    instance = load(GUARDIAN / "examples" / example)
    assert not list(validator(load(GUARDIAN / f"{name}.schema.json")).iter_errors(instance))
    MODELS[name].model_validate(instance)


@pytest.mark.parametrize(("file", "name"), sorted(CONFIGS.items()))
def test_config_instances_validate(file, name):
    data = json.loads(json.dumps(yaml.safe_load((CONFIG / file).read_text()), default=str))
    errors = list(validator(load(GUARDIAN / f"{name}.schema.json")).iter_errors(data))
    assert not errors, [e.message for e in errors]
    MODELS[name].model_validate(data)


def _strict(node: dict, path: str = "") -> None:
    if node.get("type") == "object":
        assert node.get("additionalProperties") is False, path
        assert set(node.get("required", [])) == set(node.get("properties", {})), path
        for key, sub in node.get("properties", {}).items():
            _strict(sub, f"{path}.{key}")
    if node.get("type") == "array" and isinstance(node.get("items"), dict):
        _strict(node["items"], f"{path}[]")


def test_vision_judgment_is_strict_structured_output():
    _strict(load(GUARDIAN / "vision-judgment.v1.schema.json"))


@pytest.mark.parametrize(
    "example",
    [
        "guardian-verdict.example.json",
        "guardian-verdict.in-loop.json",
        "guardian-verdict.final.json",
    ],
)
def test_merged_verdict_accepts_006_and_007_examples(example):
    schema = load(CAMPAIGN / "guardian-verdict.v1.schema.json")
    instance = load(CAMPAIGN / "examples" / example)
    assert not list(validator(schema).iter_errors(instance))
    dumped = GuardianVerdict.model_validate(instance).model_dump(
        mode="json", by_alias=True, exclude_none=True
    )
    assert not list(validator(schema).iter_errors(dumped))


def test_verdict_model_fields_match_schema():
    schema = load(CAMPAIGN / "guardian-verdict.v1.schema.json")
    assert set(GuardianVerdict.model_fields) == set(schema["properties"])
    finding = schema["properties"]["findings"]["items"]["properties"]
    assert set(gm.Finding.model_fields) == set(finding)


@pytest.fixture(scope="module")
def events() -> Draft202012Validator:
    return validator(load(EVENTS / "run-event.v1.schema.json"))


def test_all_event_examples_validate(events):
    for path in sorted((EVENTS / "examples").glob("*.json")):
        errors = list(events.iter_errors(load(path)))
        assert not errors, (path.name, [e.message for e in errors])


@pytest.mark.parametrize(
    ("example", "field", "value"),
    [
        ("guardian.finding.slop.json", "gate", "bank"),
        ("guardian.finding.slop.json", "status", "dismissed"),
        ("guardian.verdict.final.json", "route", "loop_forever"),
        ("guardian.verdict.final.json", "calibrationStatus", "maybe"),
        ("agent.step.json", "phase", "ocr"),
    ],
)
def test_wrong_payload_rejected(events, example, field, value):
    instance = copy.deepcopy(load(EVENTS / "examples" / example))
    instance["data"][field] = value
    assert list(events.iter_errors(instance))


def test_agent_step_phase_has_guardian_values():
    schema = load(EVENTS / "run-event.v1.schema.json")
    phases = set(schema["$defs"]["agentStep"]["properties"]["phase"]["enum"])
    assert {"code", "text", "vision_first", "vision_final"} <= phases


def test_config_semantics_load():
    from app.guardian.calibration import load_calibration
    from app.guardian.definition import load_definition, load_gates, load_messages

    defn = load_definition()
    assert sum(c.weight for c in defn.criteria) == 100
    assert {g.id for g in defn.hard_gates} == {"SLP-G01", "SLP-G02", "SLP-G03"}
    assert defn.check("SLP-V07").applies is False
    load_gates()
    load_messages()
    assert load_calibration().status == "uncalibrated"


def test_invalid_config_refused():
    from app.core.errors import JrError
    from app.guardian.definition import SLOP_FILE, parse_definition, read_yaml

    data = read_yaml(SLOP_FILE)
    data["criteria"][0]["weight"] = 99
    with pytest.raises(JrError) as exc:
        parse_definition(data)
    assert exc.value.code == "GUARDIAN_CONFIG_INVALID"
    data = read_yaml(SLOP_FILE)
    data["hard_gates"][0]["checks"] = ["SLP-C99"]
    with pytest.raises(JrError):
        parse_definition(data)
