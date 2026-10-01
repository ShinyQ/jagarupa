"""010 approval contracts (T009, T076): frozen state machine equals the config, schemas and
examples validate, merged 006 result and brief schemas keep earlier examples valid, revision
reasons map to 006 chips and have labels, flat schemas, and no approved field on writes."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator, FormatChecker

REPO = Path(__file__).resolve().parents[4]
APPROVAL = REPO / "contracts" / "approval"
AUDIT = REPO / "contracts" / "audit"
SPEC = REPO / "specs" / "010-approval-and-audit" / "contracts"
CONFIG = REPO / "services" / "api" / "config"


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _messages(lang: str) -> dict:
    return _load(REPO / "messages" / f"{lang}.json")


def _has_key(messages: dict, dotted: str) -> bool:
    node = messages
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return False
        node = node[part]
    return isinstance(node, str)


def test_workflow_yaml_equals_frozen_state_machine():
    frozen = _load(APPROVAL / "approval-state-machine.v1.json")
    config = yaml.safe_load((CONFIG / "approval_workflow.yaml").read_text(encoding="utf-8"))
    assert config == frozen
    Draft202012Validator(_load(APPROVAL / "approval-workflow.v1.schema.json")).validate(frozen)
    text = json.dumps(frozen)
    assert "tier" not in text and "sod" not in text


@pytest.mark.parametrize(
    "path", sorted([*APPROVAL.glob("*.json"), *AUDIT.glob("*.json")]), ids=lambda p: p.name
)
def test_repo_copy_equals_spec_and_is_flat(path):
    if path.name == "audit-entry.v1.schema.json":
        return
    repo_copy = _load(path)
    if path.name == "asset-audit-record.v1.schema.json":
        # 016 merged an optional run.traceId (see contracts/eval/patches).
        repo_copy["properties"]["run"]["properties"].pop("traceId")
    assert repo_copy == _load(SPEC / path.name)
    text = path.read_text(encoding="utf-8")
    for word in ("anyOf", "oneOf", "allOf"):
        assert f'"{word}"' not in text


EXAMPLES = {
    "approval-request.umkm-pending.json": APPROVAL / "approval-request.v1.schema.json",
    "approval-decision.export-approve.json": APPROVAL / "approval-decision.request.v1.schema.json",
    "approval-decision.seller-revise.json": APPROVAL / "approval-decision.request.v1.schema.json",
    "approval-clearance.confirm.json": APPROVAL / "approval-clearance.request.v1.schema.json",
    "notification.ready.json": APPROVAL / "notification.v1.schema.json",
    "revision-reasons.v1.json": APPROVAL / "revision-reasons.v1.schema.json",
}


@pytest.mark.parametrize(("example", "schema"), sorted(EXAMPLES.items()))
def test_approval_examples_validate(example, schema):
    Draft202012Validator(_load(schema), format_checker=FormatChecker()).validate(
        _load(APPROVAL / "examples" / example)
    )


def test_result_enum_equals_states_plus_not_applicable():
    result = _load(REPO / "contracts" / "campaign" / "campaign-result.v1.schema.json")
    states = _load(APPROVAL / "approval-state-machine.v1.json")["states"]
    assert set(result["properties"]["approval"]["enum"]) == {*states, "not_applicable"}
    brief = _load(REPO / "contracts" / "campaign" / "campaign-brief.v1.schema.json")
    assert brief["properties"]["revisionOf"]["pattern"].startswith("^ap-")


def test_revision_reasons_config_validates_and_maps_to_006_chips():
    config = yaml.safe_load((CONFIG / "revision_reasons.yaml").read_text(encoding="utf-8"))
    Draft202012Validator(_load(APPROVAL / "revision-reasons.v1.schema.json")).validate(config)
    chips006 = yaml.safe_load((CONFIG / "reason_chips.yaml").read_text(encoding="utf-8"))
    ids006 = {c["id"] for c in chips006.get("chips") or []}
    for chip in config["chips"]:
        if chip.get("maps006"):
            assert chip["maps006"] in ids006
        for lang in ("id", "en"):
            assert _has_key(_messages(lang), chip["labelKey"]), (lang, chip["labelKey"])


def test_state_and_action_labels_exist():
    frozen = _load(APPROVAL / "approval-state-machine.v1.json")
    for lang in ("id", "en"):
        messages = _messages(lang)
        for state in [*frozen["states"], "not_applicable"]:
            assert _has_key(messages, f"approval.state.{state}")
        for action in {t["action"] for t in frozen["actions"]}:
            assert _has_key(messages, f"approval.actions.{action}")


def test_notification_schema_cannot_carry_notes_or_reasons():
    props = _load(APPROVAL / "notification.v1.schema.json")["properties"]
    assert not {"note", "comment", "reason", "reasonText", "reasonChips"} & set(props)


def test_no_approved_field_on_save_asset_or_library_writes():
    """T076 (FR-032): the 011 `save_asset` tool and 003 library writes carry no approved flag."""
    save_asset = REPO / "contracts" / "mcp" / "save_asset.json"
    if save_asset.exists():
        assert not re.search(r'"approved"\s*:', save_asset.read_text(encoding="utf-8"))
    from app.library.models import LibraryAsset

    assert "approved" not in LibraryAsset.model_fields
    doc = LibraryAsset.model_validate(
        {
            "id": "la-01JLIBRARY00000001",
            "tenantId": "t-umkm-alpha",
            "fingerprint": {"sha256": "a" * 64},
            "lineage": {
                "batchId": "lb-01JBATCH0000000001",
                "uploadedBy": "u-alpha",
                "fileName": "a.jpg",
                "uploadedAt": "2026-09-30T00:00:00Z",
            },
            "createdAt": "2026-09-30T00:00:00Z",
            "updatedAt": "2026-09-30T00:00:00Z",
            "approved": True,
        }
    ).to_doc()
    assert "approved" not in doc
