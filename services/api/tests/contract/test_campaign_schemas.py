"""T008 (006): campaign contracts are valid 2020-12 schemas, flat, their examples validate, and the
merged run-event schema (001 + 003 + 004 + 005 + 006) accepts every example and rejects a wrong
payload for each new event type."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker

REPO = Path(__file__).resolve().parents[4]
CAMPAIGN = REPO / "contracts" / "campaign"
SPEC_CONTRACTS = REPO / "specs" / "006-campaign-engine" / "contracts"
EVENTS = REPO / "contracts" / "events"
EVENT_SCHEMA = EVENTS / "run-event.v1.schema.json"
PATCH = SPEC_CONTRACTS / "run-event.campaign.patch.json"
GUARDIAN_CONTRACTS = REPO / "specs" / "007-guardian-and-slop-detector" / "contracts"

SCHEMA_NAMES = [
    "campaign-brief.v1",
    "structured-brief.v1",
    "shot-spec.v1",
    "guardian-verdict.v1",
    "campaign-result.v1",
    "campaign-replay.v1",
]
EXAMPLES = {
    "campaign-brief.umkm.json": "campaign-brief.v1",
    "shot-spec.example.json": "shot-spec.v1",
    "guardian-verdict.example.json": "guardian-verdict.v1",
}
# Additive properties merged by later features (008 majorConfirmations).
NEW_EVENT_EXAMPLES = {
    "agent.step": "agent.step.json",
    "candidate.ready": "candidate.ready.json",
    "pick.requested": "pick.requested.json",
    "pick.received": "pick.received.json",
    "guardian.finding": "guardian.finding.json",
    "guardian.verdict": "guardian.verdict.json",
    "loop.iteration": "loop.iteration.json",
    "copy.ready": "copy.ready.json",
}


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _validator(schema: dict) -> Draft202012Validator:
    return Draft202012Validator(schema, format_checker=FormatChecker())


@pytest.fixture(scope="module")
def events() -> Draft202012Validator:
    return _validator(_load(EVENT_SCHEMA))


@pytest.mark.parametrize("name", SCHEMA_NAMES)
def test_campaign_schema_is_valid_2020_12(name):
    schema = _load(CAMPAIGN / f"{name}.schema.json")
    assert schema["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    Draft202012Validator.check_schema(schema)


# Later features patch these schemas additively; the repo copy equals the 006 contract plus them.
ADDITIVE_PATCHES = {
    "campaign-brief.v1": [
        REPO / "specs" / "011-campaign-library-mcp" / "contracts" / "campaign-brief.v1.patch.json",
        REPO / "specs" / "015-voice-brief" / "contracts" / "campaign-brief.v1.patch.json",
        REPO
        / "specs"
        / "008-rules-packs-compliance"
        / "contracts"
        / "campaign-brief.v1.patch.json",
        REPO / "specs" / "010-approval-and-audit" / "contracts" / "campaign-brief.v1.patch.json",
    ],
    "campaign-result.v1": [
        REPO / "specs" / "010-approval-and-audit" / "contracts" / "campaign-result.v1.patch.json"
    ],
}


def with_007_verdict(schema: dict) -> dict:
    """006 guardian verdict plus the additive 007 patch (optional fields and `$defs`)."""
    patch = _load(GUARDIAN_CONTRACTS / "guardian-verdict.v1.patch.json")
    merged = copy.deepcopy(schema)
    merged["properties"].update(patch["verdictProperties"])
    merged["properties"]["findings"]["items"]["properties"].update(patch["findingProperties"])
    merged.setdefault("$defs", {}).update(patch["defs"])
    return merged


def with_007_events(defs: dict) -> dict:
    """006 event `$defs` plus the additive 007 patch (optional fields and route values)."""
    patch = _load(GUARDIAN_CONTRACTS / "run-event.guardian.patch.json")
    merged = copy.deepcopy(defs)
    merged["guardianFinding"]["properties"].update(patch["findingProperties"])
    merged["guardianVerdict"]["properties"].update(patch["verdictProperties"])
    merged["guardianVerdict"]["properties"]["route"]["enum"].extend(patch["routeEnumAdditions"])
    # `agentStep.phase` is shared with 009 (enum union); tests/contract/test_guardian_contracts.py
    # checks the 007 values.
    return merged


def _additive(repo: object, spec: object) -> bool:
    """`repo` equals `spec` up to additive changes of later features (new properties, appended
    enum values, descriptions), e.g. the 014 brief patch."""
    if isinstance(spec, dict) and isinstance(repo, dict):
        for key, value in spec.items():
            if key == "description":
                continue
            if key not in repo:
                return False
            if key == "enum":
                if repo[key][: len(value)] != value:
                    return False
            elif not _additive(repo[key], value):
                return False
        return True
    return repo == spec


@pytest.mark.parametrize("name", SCHEMA_NAMES)
def test_repo_copy_matches_spec_contract(name):
    expected = _load(SPEC_CONTRACTS / f"{name}.schema.json")
    for patch in ADDITIVE_PATCHES.get(name, []):
        body = _load(patch)
        expected["properties"].update(body["properties"])
        if "approvalEnum" in body:
            expected["properties"]["approval"]["enum"] = body["approvalEnum"]
    if name == "guardian-verdict.v1":
        expected = with_007_verdict(expected)
    repo = _load(CAMPAIGN / f"{name}.schema.json")
    if name == "campaign-brief.v1":
        # 014 also patches the brief additively (occasions, occasionLabel, candidateCount).
        assert _additive(repo, expected)
    else:
        assert repo == expected


@pytest.mark.parametrize("path", sorted(CAMPAIGN.rglob("*.json")), ids=lambda p: p.name)
def test_campaign_contracts_have_no_combinators(path):
    text = path.read_text(encoding="utf-8")
    for word in ("anyOf", "oneOf", "allOf"):
        assert f'"{word}"' not in text, f"{path.name} uses {word}"


@pytest.mark.parametrize(("example", "schema"), sorted(EXAMPLES.items()))
def test_campaign_examples_validate(example, schema):
    instance = _load(CAMPAIGN / "examples" / example)
    assert instance == _load(SPEC_CONTRACTS / "examples" / example)
    errors = list(_validator(_load(CAMPAIGN / f"{schema}.schema.json")).iter_errors(instance))
    assert not errors, [e.message for e in errors]


def test_event_schema_is_valid_and_flat():
    schema = _load(EVENT_SCHEMA)
    Draft202012Validator.check_schema(schema)
    text = EVENT_SCHEMA.read_text(encoding="utf-8")
    for word in ("anyOf", "oneOf", "allOf"):
        assert f'"{word}"' not in text


def _contiguous(seq: list, part: list) -> bool:
    return any(seq[i : i + len(part)] == part for i in range(len(seq) - len(part) + 1))


def test_patch_is_merged():
    """Enum entries appended, `$defs` present and the if/then blocks nested as else-branches in
    patch order (after the 001 to 005 blocks). Later features (007 to 009) append their own blocks
    after these and may add optional properties to a 006 definition (009 `agentStep.phase`)."""
    patch = _load(PATCH)
    schema = _load(EVENT_SCHEMA)
    enum = schema["properties"]["type"]["enum"]
    assert _contiguous(enum, patch["enumAdditions"])
    for name, definition in with_007_events(patch["defs"]).items():
        merged = schema["$defs"][name]
        assert {k: v for k, v in merged.items() if k != "properties"} == {
            k: v for k, v in definition.items() if k != "properties"
        }
        for prop, value in (definition.get("properties") or {}).items():
            assert merged["properties"][prop] == value
    chain, node = [], schema
    while "if" in node:
        chain.append((node["if"], node["then"]))
        node = node.get("else", {})
    assert node == {}
    assert _contiguous(chain, [(b["if"], b["then"]) for b in patch["ifThen"]])
    assert [c[0]["properties"]["type"]["const"] for c in chain] == enum


@pytest.mark.parametrize("path", sorted((EVENTS / "examples").glob("*.json")), ids=lambda p: p.name)
def test_every_event_example_validates(events, path):
    errors = list(events.iter_errors(_load(path)))
    assert not errors, [e.message for e in errors]


def test_new_event_examples_match_spec():
    for file in [
        *NEW_EVENT_EXAMPLES.values(),
        "run.succeeded.campaign.json",
        "guardrail.blocked.g3.json",
    ]:
        assert _load(EVENTS / "examples" / file) == _load(SPEC_CONTRACTS / "examples" / file), file


def _wrong_payloads(event: dict) -> list[dict]:
    extra = copy.deepcopy(event)
    extra["data"]["unexpected"] = True
    missing = copy.deepcopy(event)
    missing["data"].pop(next(iter(missing["data"])))
    return [extra, missing]


@pytest.mark.parametrize(("event_type", "file"), sorted(NEW_EVENT_EXAMPLES.items()))
def test_new_event_type_rejects_wrong_payload(events, event_type, file):
    event = _load(EVENTS / "examples" / file)
    assert event["type"] == event_type
    for bad in _wrong_payloads(event):
        assert list(events.iter_errors(bad)), f"{event_type} accepted {bad['data']}"
    # A payload of another new type must not pass under this type.
    other = next(f for t, f in NEW_EVENT_EXAMPLES.items() if t != event_type)
    swapped = copy.deepcopy(event)
    swapped["data"] = _load(EVENTS / "examples" / other)["data"]
    assert list(events.iter_errors(swapped))


def test_agent_step_rejects_unknown_agent_and_status(events):
    event = _load(EVENTS / "examples" / "agent.step.json")
    for field, value in (("agent", "planner"), ("status", "done")):
        bad = copy.deepcopy(event)
        bad["data"][field] = value
        assert list(events.iter_errors(bad))


def test_g3_blocked_example_is_non_terminal_stage(events):
    event = _load(EVENTS / "examples" / "guardrail.blocked.g3.json")
    patch = _load(PATCH)["guardrailBlockedAdditions"]
    assert event["data"]["stage"] == patch["nonTerminalStage"]
    assert event["data"]["reasonCode"] in patch["reasonCodes"]


def test_campaign_terminal_result_matches_result_schema():
    event = _load(EVENTS / "examples" / "run.succeeded.campaign.json")
    result_schema = _load(CAMPAIGN / _load(PATCH)["terminalResultSchema"])
    validator = _validator(result_schema)
    assert not list(validator.iter_errors(event["data"]["result"]))
    bad = copy.deepcopy(event["data"]["result"])
    bad["loopsUsed"] = 3
    assert list(validator.iter_errors(bad))
