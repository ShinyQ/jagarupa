"""Approval on export (T086, FR-057, research R23): the owner's explicit download, ZIP or share
action is the approval (`approve_by_export`, workflowVersion 2). Method required, targets must be
eligible, method and targets recorded in the decision, the audit entry and the sealed records;
workflowVersion 1 decisions stay readable."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from app.approval.workflow import workflow
from app.core.errors import JrError
from tests.approval.conftest import finding
from tests.conftest import TENANT_A

ROOT = Path(__file__).resolve().parents[4]
REQUEST_SCHEMA = json.loads(
    (ROOT / "contracts/approval/approval-request.v1.schema.json").read_text(encoding="utf-8")
)


def _valid(view: dict) -> None:
    errors = list(Draft202012Validator(REQUEST_SCHEMA).iter_errors(view))
    assert not errors, errors[0].message


def test_workflow_v2_export_trigger():
    flow = workflow()
    assert flow.version == 2 and flow.policy_steps == ("seller_export_approval",)
    for state in ("pending_approval", "changes_requested"):
        t = flow.transition(state, "approve_by_export", "owner")
        assert t.to_state == "approved" and t.trigger == "export_action"
        assert t.methods == ("download", "zip", "share")
    with pytest.raises(JrError):
        flow.transition("pending_approval", "seller_approve", "owner")


async def test_method_required_and_targets_must_be_eligible(aenv):
    seeded = await aenv.seed(findings={"wa_status_9x16": [finding("SAFE-01", "BLOCKER")]})
    ctx = aenv.ctx()
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    body = {"action": "approve_by_export", "etag": view["etag"], "round": 0}
    with pytest.raises(JrError) as err:
        await aenv.service.decide(ctx, seeded["approvalId"], body)
    assert err.value.code == "APPROVAL_METHOD_REQUIRED"
    assert err.value.details == {"allowed": ["download", "zip", "share"]}
    blocked = seeded["assetIds"]["wa_status_9x16"]
    with pytest.raises(JrError) as err:
        await aenv.service.decide(
            ctx,
            seeded["approvalId"],
            {**body, "method": "share", "composedAssetIds": [blocked]},
        )
    assert err.value.code == "APPROVAL_METHOD_REQUIRED"
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    assert view["state"] == "pending_approval" and view["decisions"] == []
    assert not [e for e in aenv.env.audit.entries if e["type"] == "asset_audit_record"]


async def test_share_records_method_everywhere(aenv):
    seeded = await aenv.seed()
    ctx = aenv.ctx()
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    ig = seeded["assetIds"]["ig_feed_4x5"]
    view = await aenv.service.decide(
        ctx,
        seeded["approvalId"],
        {
            "action": "approve_by_export",
            "method": "share",
            "composedAssetIds": [ig, ig],
            "etag": view["etag"],
            "round": 0,
        },
    )
    _valid(view)
    assert view["state"] == "approved"
    decision = view["decisions"][-1]
    assert decision["action"] == "approve_by_export"
    assert decision["method"] == "share" and decision["exportTargets"] == [ig]
    # The approval covers every eligible asset, not only the targets.
    assert len(view["eligibleAssets"]) == 2 and all(a["approved"] for a in view["eligibleAssets"])

    entry = next(
        e for e in aenv.env.audit.entries if e.get("action") == "approval.approved_by_export"
    )
    assert entry["after"]["method"] == "share" and entry["after"]["exportTargets"] == [ig]
    assert sorted(entry["after"]["assetIds"]) == sorted(seeded["assetIds"].values())
    records = [e for e in aenv.env.audit.entries if e["type"] == "asset_audit_record"]
    assert len(records) == 2
    for record in records:
        assert record["request"]["workflowVersion"] == 2
        assert record["request"]["policySteps"] == ["seller_export_approval"]
        last = record["decisions"][-1]
        assert last["action"] == "approve_by_export" and last["method"] == "share"
        assert last["exportTargets"] == [ig]


async def test_export_readiness_flags_open_items(aenv):
    seeded = await aenv.seed(
        findings={"ig_feed_4x5": [finding("BPOM-FOOD-02", "MAJOR")]},
        missing_verdict=("wa_status_9x16",),
    )
    ready = await aenv.service.export_readiness(aenv.ctx(), seeded["runId"])
    ig = seeded["assetIds"]["ig_feed_4x5"]
    assert ready == {ig: {"eligible": True, "needsConfirmation": True}}


async def test_workflow_v1_decision_stays_readable(aenv):
    seeded = await aenv.seed()
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    view = await aenv.service.decide(
        aenv.ctx(),
        seeded["approvalId"],
        {"action": "approve_by_export", "method": "zip", "etag": view["etag"], "round": 0},
    )
    request, etag = await aenv.service.deps.repo.get(aenv.ctx(), seeded["approvalId"])
    legacy = dict(request["decisions"][-1])
    legacy["action"] = "seller_approve"
    legacy.pop("method", None)
    legacy.pop("exportTargets", None)
    request["decisions"][-1] = legacy
    request["policy"] = {"workflowVersion": 1, "steps": ["seller_decision"]}
    await aenv.service.deps.repo.replace(aenv.ctx(), request, etag)
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    _valid(view)
    assert view["decisions"][-1]["action"] == "approve_by_export"
    assert view["decisions"][-1]["method"] is None


def test_listing_pack_gate_offers_export_before_approval():
    from app.composer.export import ListingPackService

    svc = ListingPackService.__new__(ListingPackService)
    doc = {"id": "ca-01JCAIGFEED000000001", "status": "composed", "file": {"ref": "x"}}
    ready = {doc["id"]: {"eligible": True, "needsConfirmation": True}}
    assert svc._lock("pending_approval", doc, ready) is None
    assert svc._lock("changes_requested", doc, {}) == "not_eligible"
    assert svc._lock("withdrawn", doc, ready) == "approval_withdrawn"
    assert svc._lock("not_available", doc, ready) == "approval_not_available"
    assert svc._lock("approved", doc) == "not_eligible"
    assert svc._lock("approved", {**doc, "approved": True}) is None
    blocked = {**doc, "preflight": [{"status": "fail", "severity": "BLOCKER"}]}
    assert svc._lock("pending_approval", blocked, ready) == "open_blocker"
    # Files are delivered only once the decision service marked the asset approved.
    assert svc._deliver_lock("pending_approval", doc) == "awaiting_approval"
    assert svc._deliver_lock("approved", doc) == "not_eligible"
    assert svc._deliver_lock("approved", {**doc, "approved": True}) is None


async def test_v1_pending_request_seals_under_current_policy(aenv):
    seeded = await aenv.seed()
    ctx = aenv.ctx()
    request, etag = await aenv.service.deps.repo.get(ctx, seeded["approvalId"])
    request["policy"] = {"workflowVersion": 1, "steps": ["seller_decision"]}
    await aenv.service.deps.repo.replace(ctx, request, etag)
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    await aenv.service.decide(
        ctx,
        seeded["approvalId"],
        {"action": "approve_by_export", "method": "download", "etag": view["etag"], "round": 0},
    )
    for record in [e for e in aenv.env.audit.entries if e["type"] == "asset_audit_record"]:
        assert record["request"]["workflowVersion"] == 2
        assert record["request"]["policySteps"] == ["seller_export_approval"]
