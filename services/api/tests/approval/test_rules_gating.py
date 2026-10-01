"""008 integration (FR-010, FR-013, FR-027): open MAJOR findings from the run rules view gate the
approval, the clearance goes through the 008 confirmation service (also for demo sessions at
approval time) and the sealed record lists the confirmation and the rules findings."""

from __future__ import annotations

from app.rules.confirmations import confirmation_id
from tests.conftest import TENANT_A

RULE = {
    "ruleId": "BPOM-FOOD-02",
    "severity": "MAJOR",
    "field": "copy.headline",
    "messageKey": "rules.BPOM-FOOD-02.title",
    "checkType": "text",
    "detector": "deterministic",
    "packId": "reg/bpom-food",
    "packVersion": 1,
    "verified": False,
    "fix": "rewrite",
    "target": "copywriter",
    "fingerprint": "9f2c4b7a1d3e5f60",
    "explanation": {"seller": {"id": "Klaim perlu izin edar.", "en": "Claim needs a permit."}},
}


async def test_rules_major_gates_and_is_confirmed_through_008(aenv):
    seeded = await aenv.seed()
    ctx = aenv.ctx()
    key = (TENANT_A, seeded["runId"])
    run = aenv.env.runs.runs[key]
    run["campaign"]["rules"] = {
        "packVersions": [{"packId": "reg/bpom-food", "version": 1}],
        "rulesFingerprint": "a" * 16,
    }
    await aenv.repo.put_doc(
        ctx,
        {
            "id": "cand-01JCANDRULES000001",
            "type": "campaign_candidate",
            "runId": seeded["runId"],
            "verdicts": [{"stage": "final", "rulesFindings": [RULE]}],
        },
    )
    view = await aenv.view(TENANT_A, seeded["approvalId"])
    assert [i["ruleId"] for i in view["openItems"]] == ["BPOM-FOOD-02"]
    view = await aenv.service.clear(
        ctx,
        seeded["approvalId"],
        {
            "kind": "confirm",
            "findingFingerprint": RULE["fingerprint"],
            "ruleId": RULE["ruleId"],
            "reasonId": "other",
            "reasonText": "Izin edar sudah dicek manual",
        },
    )
    assert view["openItems"] == []
    doc = next(iter(aenv.repo.of(TENANT_A, "rule_confirmation")))
    assert doc["id"] == confirmation_id(seeded["runId"], RULE["fingerprint"])
    view = await aenv.service.decide(
        ctx,
        seeded["approvalId"],
        {"action": "approve_by_export", "method": "zip", "etag": view["etag"], "round": 0},
    )
    assert view["state"] == "approved"
    record = next(e for e in aenv.env.audit.entries if e["type"] == "asset_audit_record")
    assert record["clearances"][0]["confirmationId"] == doc["id"]
    assert record["guardian"]["runFindings"][0]["source"] == "rules"
