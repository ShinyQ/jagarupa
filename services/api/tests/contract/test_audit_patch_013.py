"""T012: the 013 audit actions are registered and their `after` shapes
(contracts/health/audit-actions.v1.schema.json) accept the entries the api writes and reject
objects with extra (text) fields."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from app.tenancy.audit import AUDIT_ACTIONS

PATCH = (
    Path(__file__).resolve().parents[4] / "contracts" / "health" / "audit-actions.v1.schema.json"
)
QUERY = {"from": "2026-09-01", "to": "2026-09-30", "brandId": None, "channelId": None}


def validator(definition: str) -> Draft202012Validator:
    schema = json.loads(PATCH.read_text(encoding="utf-8"))
    return Draft202012Validator({"$ref": f"#/$defs/{definition}", "$defs": schema["$defs"]})


def test_actions_registered():
    schema = json.loads(PATCH.read_text(encoding="utf-8"))
    assert set(schema["actionsAdded"]) <= AUDIT_ACTIONS


@pytest.mark.parametrize(
    ("definition", "after"),
    [
        (
            "RulesPrecheckRefusedAfter",
            {
                "ruleIds": ["HAL-01"],
                "severities": ["BLOCKER"],
                "packVersions": ["umkm-food@3"],
                "stage": "precheck",
            },
        ),
        (
            "RulesPrecheckRefusedAfter",
            {
                "ruleIds": ["HAL-01"],
                "severities": ["BLOCKER"],
                "packVersions": [],
                "stage": "precheck",
            },
        ),
        ("HealthExportedAfter", {"format": "xlsx", "scope": "tenant", "query": QUERY}),
        ("HealthOpsViewedAfter", {"section": "tenants", "query": {**QUERY, "page": 1}}),
        ("HealthOpsRefusedAfter", {"reason": "demo_session"}),
    ],
)
def test_after_shapes_accepted(definition, after):
    assert not list(validator(definition).iter_errors(after))


@pytest.mark.parametrize(
    ("definition", "after"),
    [
        (
            "RulesPrecheckRefusedAfter",
            {
                "ruleIds": ["HAL-01"],
                "severities": ["BLOCKER"],
                "packVersions": [],
                "stage": "precheck",
                "message": "Klaim 100% halal tidak boleh",
            },
        ),
        (
            "RulesPrecheckRefusedAfter",
            {
                "ruleIds": ["HAL-01"],
                "severities": ["MAJOR"],
                "packVersions": [],
                "stage": "precheck",
            },
        ),
        ("HealthExportedAfter", {"format": "xlsx", "scope": "tenant", "query": QUERY, "note": "x"}),
        ("HealthExportedAfter", {"format": "xlsx", "scope": "tenant", "query": {"v": 1.5}}),
        ("HealthOpsViewedAfter", {"section": "overview", "query": {}, "values": {"runs": 5}}),
        ("HealthOpsRefusedAfter", {"reason": "not_allowlisted", "detail": "user text"}),
    ],
)
def test_after_shapes_reject_text(definition, after):
    assert list(validator(definition).iter_errors(after))


async def test_written_entries_match_shapes():
    from types import SimpleNamespace

    from app.health.precheck_audit import refusal_after

    after = refusal_after(
        [SimpleNamespace(ruleId="HAL-01", severity="BLOCKER", packId="umkm-food", packVersion=2)]
    )
    assert not list(validator("RulesPrecheckRefusedAfter").iter_errors(after))
