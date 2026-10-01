"""US1 approval flow (T038): gates, BLOCKER exclusion, stale hashes, revise chips, replay,
approved marks, result mirror and sealed records."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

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


async def test_major_blocks_until_confirmed_then_approve_seals(aenv):
    seeded = await aenv.seed(
        findings={"ig_feed_4x5": [finding("BPOM-FOOD-02", "MAJOR"), finding("CH-009", "MINOR")]}
    )
    ctx = aenv.ctx()
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    _valid(view)
    assert view["state"] == "pending_approval" and view["blockedReason"] == "open_items"
    assert [i["ruleId"] for i in view["openItems"]] == ["BPOM-FOOD-02"]  # MINOR never gates
    body = {
        "action": "approve_by_export",
        "method": "zip",
        "etag": view["etag"],
        "round": view["round"],
    }
    with pytest.raises(JrError) as err:
        await aenv.service.decide(ctx, seeded["approvalId"], body)
    assert err.value.code == "APPROVAL_OPEN_ITEMS"

    item = view["openItems"][0]
    with pytest.raises(JrError) as err:
        await aenv.service.clear(
            ctx,
            seeded["approvalId"],
            {
                "kind": "confirm",
                "findingFingerprint": item["findingFingerprint"],
                "reasonId": "other",
            },
        )
    assert err.value.code == "CONFIRMATION_REASON_INVALID"
    view = await aenv.service.clear(
        ctx,
        seeded["approvalId"],
        {
            "kind": "confirm",
            "findingFingerprint": item["findingFingerprint"],
            "reasonId": "other",
            "reasonText": "Izin edar sudah dicek manual",
        },
    )
    assert view["openItems"] == [] and "approve_by_export" in view["allowedActions"]

    view = await aenv.service.decide(
        ctx, seeded["approvalId"], {**body, "etag": view["etag"], "round": view["round"]}
    )
    _valid(view)
    assert view["state"] == "approved" and view["round"] == 1
    assert all(a["approved"] and a["auditRecordId"] for a in view["eligibleAssets"])

    result = aenv.repo.of(TENANT_A, "campaign_result")[0]
    assert result["approval"] == "approved" and result["approvalId"] == seeded["approvalId"]
    for asset in aenv.repo.of(TENANT_A, "composed_asset"):
        assert asset["approved"] is True and asset["approvalId"] == seeded["approvalId"]
    records = [e for e in aenv.env.audit.entries if e["type"] == "asset_audit_record"]
    assert len(records) == 2
    assert records[0]["clearances"][0]["ruleId"] == "BPOM-FOOD-02"
    actions = [e["action"] for e in aenv.env.audit.entries if e["tenantId"] == TENANT_A]
    assert "approval.cleared" in actions and "approval.approved_by_export" in actions
    # Terminal: no further decision.
    with pytest.raises(JrError) as err:
        await aenv.service.decide(
            ctx, seeded["approvalId"], {**body, "etag": view["etag"], "round": 1}
        )
    assert err.value.code == "APPROVAL_INVALID_TRANSITION"


async def test_blocker_excluded_and_never_clearable(aenv):
    seeded = await aenv.seed(findings={"wa_status_9x16": [finding("SAFE-01", "BLOCKER")]})
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    assert [e["reason"] for e in view["excludedAssets"]] == ["blocker_finding"]
    assert len(view["eligibleAssets"]) == 1
    from app.approval.eligibility import fingerprint

    fp = fingerprint(finding("SAFE-01", "BLOCKER"), "final", seeded["assetIds"]["wa_status_9x16"])
    with pytest.raises(JrError) as err:
        await aenv.service.clear(
            aenv.ctx(),
            seeded["approvalId"],
            {
                "kind": "confirm",
                "findingFingerprint": fp,
                "reasonId": "other",
                "reasonText": "x" * 12,
            },
        )
    assert err.value.code == "RULE_NOT_OVERRIDABLE"
    assert not aenv.repo.of(TENANT_A, "rule_confirmation")
    view = await aenv.service.decide(
        aenv.ctx(),
        seeded["approvalId"],
        {"action": "approve_by_export", "method": "zip", "etag": view["etag"], "round": 0},
    )
    blocked = next(
        a for a in aenv.repo.of(TENANT_A, "composed_asset") if a["channelId"] == "wa_status_9x16"
    )
    assert view["state"] == "approved" and not blocked.get("approved")


async def test_no_verdict_means_no_eligible_asset(aenv):
    seeded = await aenv.seed(missing_verdict=("ig_feed_4x5", "wa_status_9x16"))
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    assert {e["reason"] for e in view["excludedAssets"]} == {"final_gate_missing"}
    with pytest.raises(JrError) as err:
        await aenv.service.decide(
            aenv.ctx(),
            seeded["approvalId"],
            {"action": "approve_by_export", "method": "zip", "etag": view["etag"], "round": 0},
        )
    assert err.value.code == "APPROVAL_NO_ELIGIBLE_ASSETS"


async def test_stale_hash_and_conflict(aenv):
    seeded = await aenv.seed()
    ctx = aenv.ctx()
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    asset = aenv.repo.of(TENANT_A, "composed_asset")[0]
    asset["file"]["contentHash"] = "f" * 64
    await aenv.repo.put_doc(ctx, asset)
    body = {"action": "approve_by_export", "method": "zip", "etag": view["etag"], "round": 0}
    with pytest.raises(JrError) as err:
        await aenv.service.decide(ctx, seeded["approvalId"], body)
    assert err.value.code == "APPROVAL_STALE"
    with pytest.raises(JrError) as err:
        await aenv.service.decide(ctx, seeded["approvalId"], body)  # old etag
    assert err.value.code == "APPROVAL_CONFLICT"
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    view = await aenv.service.decide(ctx, seeded["approvalId"], {**body, "etag": view["etag"]})
    assert view["state"] == "approved"


async def test_safety_review_needs_acknowledgement(aenv):
    seeded = await aenv.seed(safety={"ig_feed_4x5": 2})
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    assert [i["kind"] for i in view["openItems"]] == ["safety_review"]
    ig = seeded["assetIds"]["ig_feed_4x5"]
    view = await aenv.service.decide(
        aenv.ctx(),
        seeded["approvalId"],
        {
            "action": "approve_by_export",
            "method": "zip",
            "etag": view["etag"],
            "round": 0,
            "acknowledgeSafetyReview": [ig],
        },
    )
    record = next(
        e
        for e in aenv.env.audit.entries
        if e["type"] == "asset_audit_record" and e["asset"]["composedAssetId"] == ig
    )
    assert record["safety"]["acknowledgedBy"]


async def test_revise_requires_chip_and_prefills(aenv):
    seeded = await aenv.seed()
    ctx = aenv.ctx()
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    base = {"action": "seller_revise", "etag": view["etag"], "round": 0}
    with pytest.raises(JrError) as err:
        await aenv.service.decide(ctx, seeded["approvalId"], base)
    assert err.value.code == "APPROVAL_COMMENT_REQUIRED"
    with pytest.raises(JrError) as err:
        await aenv.service.decide(ctx, seeded["approvalId"], {**base, "reasonChips": ["lainnya"]})
    assert err.value.code == "APPROVAL_COMMENT_REQUIRED"
    view = await aenv.service.decide(
        ctx, seeded["approvalId"], {**base, "reasonChips": ["harga_salah"], "note": "Harga 15rb"}
    )
    assert view["state"] == "changes_requested" and view["round"] == 1
    prefill = await aenv.service.revision_prefill(ctx, seeded["approvalId"])
    assert prefill["brief"]["revisionOf"] == seeded["approvalId"]
    assert prefill["feedback"] == {"chips": ["harga_salah"], "note": "Harga 15rb"}
    assert aenv.repo.of(TENANT_A, "campaign_result")[0]["approval"] == "changes_requested"
    # Notes and chips never reach audit entries.
    entry = next(e for e in aenv.env.audit.entries if e["action"] == "approval.seller_revised")
    assert "Harga" not in json.dumps(entry) and "harga_salah" not in json.dumps(entry)

    # A revision run supersedes the revised request when its result creates a request.
    revised = await aenv.seed(run_input={**prefill["brief"]})
    old = await aenv.view(TENANT_A, seeded["approvalId"])
    assert old["state"] == "withdrawn" and old["supersededBy"] == revised["approvalId"]
    assert old["decisions"][-1]["action"] == "superseded"


async def test_replay_and_empty_results_are_not_applicable(aenv):
    seeded = await aenv.seed(kind="campaign_replay")
    assert seeded["request"] is None
    view = await aenv.service.for_run(aenv.ctx(), seeded["runId"])
    assert view["state"] == "not_applicable" and view["notApplicableReason"] == "replay"
    _valid(view)


async def test_owner_notification(aenv):
    seeded = await aenv.seed()
    listed = await aenv.service.notifications.list(aenv.ctx())
    assert listed["unread"] == 1
    item = listed["items"][0]
    assert item["kind"] == "ready_for_approval" and item["approvalId"] == seeded["approvalId"]
    await aenv.service.notifications.mark_read(aenv.ctx(), None, True)
    assert (await aenv.service.notifications.list(aenv.ctx()))["unread"] == 0
