"""T011 (014): notification and audit patches are flat and well formed; the `plan.*` audit
after-shapes carry ids and counts only (free text rejected)."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from app.tenancy.audit import AUDIT_ACTIONS

REPO = Path(__file__).resolve().parents[4]
PATCHES = REPO / "contracts" / "planner" / "patches"
AUDIT_PATCH = PATCHES / "audit-entry.v1.patch.json"
NOTIFICATION_PATCH = PATCHES / "notification.v1.patch.json"
AUDIT_BASE = REPO / "contracts" / "audit" / "audit-entry.v1.schema.json"
NOTIFICATION_BASE = REPO / "contracts" / "approval" / "notification.v1.schema.json"
PLAN_ACTIONS = {"plan.confirmed", "plan.edited", "plan.cancelled", "plan.item_cancelled"}
NEW_KINDS = {"moment_upcoming", "plan_items_waiting", "plan_item_attention"}

SAMPLES = {
    "PlanConfirmedAfter": {
        "planId": "pl-01JBPLAN1111X1212",
        "itemCount": 6,
        "maxCredits": 48,
        "typicalIdr": 30000,
        "calendarVersion": "2026.10.1",
    },
    "PlanEditedAfter": {
        "planId": "pl-01JBPLAN1111X1212",
        "added": 1,
        "removed": 0,
        "edited": 2,
        "seriesLookChanged": False,
    },
    "PlanCancelledAfter": {
        "planId": "pl-01JBPLAN1111X1212",
        "cancelledItems": 3,
        "startedItemsCancelled": 1,
    },
    "PlanItemCancelledAfter": {
        "planId": "pl-01JBPLAN1111X1212",
        "itemId": "pi-01JBITEM1111X1212",
        "runId": "r-01JBRUN11111X1212",
    },
}


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _walk_keys(node):
    if isinstance(node, dict):
        for key, value in node.items():
            yield key
            yield from _walk_keys(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk_keys(value)


@pytest.mark.parametrize("path", [AUDIT_PATCH, NOTIFICATION_PATCH], ids=lambda p: p.name)
def test_patch_flat(path):
    assert not set(_walk_keys(_load(path))) & {"anyOf", "oneOf", "allOf"}


def test_notification_patch_shape():
    patch = _load(NOTIFICATION_PATCH)
    assert set(patch["enumAdditions"]["kind"]) == NEW_KINDS
    for prop in patch["properties"].values():
        Draft202012Validator.check_schema(prop)
    assert "tenantId" not in patch["properties"]


def test_audit_patch_actions():
    patch = _load(AUDIT_PATCH)
    assert set(patch["actionsAdded"]) == PLAN_ACTIONS
    assert set(patch["$defs"]) == set(SAMPLES)


@pytest.mark.parametrize("name", sorted(SAMPLES))
def test_audit_after_shapes(name):
    patch = _load(AUDIT_PATCH)
    schema = {"$schema": patch["$schema"], "$defs": patch["$defs"], "$ref": f"#/$defs/{name}"}
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)
    assert list(validator.iter_errors(SAMPLES[name])) == []
    assert list(validator.iter_errors({**SAMPLES[name], "note": "x"}))


def test_audit_actions_registered():
    assert PLAN_ACTIONS <= AUDIT_ACTIONS


def test_merged_notification_kinds():
    if not NOTIFICATION_BASE.is_file():
        pytest.skip("010 notification schema not merged yet")
    base = copy.deepcopy(_load(NOTIFICATION_BASE))
    patch = _load(NOTIFICATION_PATCH)
    merged = [*base["properties"]["kind"]["enum"], *patch["enumAdditions"]["kind"]]
    assert len(merged) == len(set(merged))
    base["properties"]["kind"]["enum"] = merged
    kind = Draft202012Validator(base["properties"]["kind"])
    for value in NEW_KINDS:
        assert not list(kind.iter_errors(value))


def test_merged_audit_actions():
    if not AUDIT_BASE.is_file():
        pytest.skip("audit entry schema not published yet")
    base = _load(AUDIT_BASE)
    action = base["properties"]["action"]
    merged = [*action.get("enum", []), *_load(AUDIT_PATCH)["actionsAdded"]]
    validator = Draft202012Validator({**action, "enum": merged})
    for value in PLAN_ACTIONS:
        assert not list(validator.iter_errors(value))
