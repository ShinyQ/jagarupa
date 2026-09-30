"""Cross-tenant negative suite for 010 (T075, FR-050, FR-051): tenant B sees tenant A's
approvals, records, chain and notifications exactly like missing ids."""

from __future__ import annotations

from tests.approval.conftest import aenv, approve  # noqa: F401 - fixture
from tests.conftest import TENANT_A, TENANT_B, USER_B

MISSING_AP = "ap-01JMISSING000000000"
MISSING_AAR = "aar-01JMISSING00000000"


async def test_tenant_b_cannot_reach_tenant_a(aenv):  # noqa: F811
    seeded = await aenv.seed()
    await approve(aenv, seeded)
    rid = next(e["id"] for e in aenv.env.audit.entries if e["type"] == "asset_audit_record")
    ap = seeded["approvalId"]
    async with aenv.env.client_for(TENANT_B, USER_B) as client:
        pairs = [
            (f"/api/v1/approvals/{ap}", f"/api/v1/approvals/{MISSING_AP}"),
            (
                f"/api/v1/runs/{seeded['runId']}/approval",
                "/api/v1/runs/r-01JMISSING00000000/approval",
            ),
            (
                f"/api/v1/approvals/{ap}/revision-prefill",
                f"/api/v1/approvals/{MISSING_AP}/revision-prefill",
            ),
            (
                f"/api/v1/approvals/{ap}/audit-export",
                f"/api/v1/approvals/{MISSING_AP}/audit-export",
            ),
            (f"/api/v1/audit/records/{rid}", f"/api/v1/audit/records/{MISSING_AAR}"),
        ]
        for theirs, missing in pairs:
            a, b = await client.get(theirs), await client.get(missing)
            assert a.status_code == b.status_code == 404, theirs
            assert a.json()["error"]["code"] == b.json()["error"]["code"]
        body = {"action": "seller_revise", "etag": "x", "round": 1, "reasonChips": ["ganti_gaya"]}
        res = await client.post(f"/api/v1/approvals/{ap}/decisions", json=body)
        assert res.status_code == 404
        res = await client.post(
            f"/api/v1/approvals/{ap}/clearances",
            json={"kind": "confirm", "findingFingerprint": "a" * 16, "reasonId": "other"},
        )
        assert res.status_code == 404
        page = (await client.get("/api/v1/audit/records")).json()
        assert page["total"] == 0 and page["items"] == []
        notes = (await client.get("/api/v1/notifications")).json()
        assert notes["items"] == [] and notes["unread"] == 0
        verify = (await client.get("/api/v1/audit/chain/verify", params={"mode": "full"})).json()
        assert verify["status"] == "intact"
        assert (await client.get(f"/api/v1/ops/audit/{TENANT_A}/records")).status_code == 403
    assert not [
        e for e in aenv.env.audit.entries if e["tenantId"] == TENANT_B and TENANT_A in str(e)
    ]
