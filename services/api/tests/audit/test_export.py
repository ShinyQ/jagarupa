"""Audit viewer and export (T053, FR-040, FR-044, FR-045)."""

from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from tests.approval.conftest import aenv, approve  # noqa: F401 - fixture
from tests.conftest import TENANT_A

AUDIT = Path(__file__).resolve().parents[4] / "contracts" / "audit"


def _schema(name: str) -> dict:
    return json.loads((AUDIT / name).read_text(encoding="utf-8"))


async def test_export_viewer_and_record(aenv):  # noqa: F811
    seeded = await aenv.seed(run_input=None)
    # A library asset used by the run that no longer exists is recorded as deleted.
    await aenv.repo.put_doc(
        aenv.ctx(),
        {
            **aenv.repo.of(TENANT_A, "composed_asset")[0],
            "lineage": {"libraryAssetIds": ["la-01JGONE000000000001"]},
        },
    )
    await approve(aenv, seeded)
    async with aenv.env.client_for(TENANT_A) as client:
        res = await client.get(f"/api/v1/approvals/{seeded['approvalId']}/audit-export")
        assert res.status_code == 200, res.text
        export = res.json()
        record_schema = _schema("asset-audit-record.v1.schema.json")
        registry = Registry().with_resource(
            "asset-audit-record.v1.schema.json", Resource.from_contents(record_schema)
        )
        Draft202012Validator(
            _schema("audit-export.v1.schema.json"),
            registry=registry,
            format_checker=FormatChecker(),
        ).validate(export)
        assert export["chain"]["status"] == "intact" and len(export["records"]) == 2
        record = export["records"][0]
        for section in _schema("asset-audit-record.v1.schema.json")["required"]:
            assert section in record
        deleted = [a for r in export["records"] for a in r["libraryAssets"] if a["deleted"]]
        assert deleted and deleted[0]["assetId"] == "la-01JGONE000000000001"
        assert "@" not in json.dumps(export)  # no emails

        page = (await client.get("/api/v1/audit/records")).json()
        assert page["total"] == 2 and page["page"] == 1
        summary_schema = _schema("audit-record-summary.v1.schema.json")
        for item in page["items"]:
            Draft202012Validator(summary_schema, format_checker=FormatChecker()).validate(item)
        channel = page["items"][0]["channelId"]
        filtered = (await client.get("/api/v1/audit/records", params={"channelId": channel})).json()
        assert filtered["total"] == 1
        one = await client.get(f"/api/v1/audit/records/{page['items'][0]['recordId']}")
        assert one.status_code == 200 and one.json()["chain"]["seq"] == page["items"][0]["seq"]

        verify = (await client.get("/api/v1/audit/chain/verify", params={"mode": "full"})).json()
        Draft202012Validator(_schema("audit-chain-verify.v1.schema.json")).validate(verify)
        assert verify["status"] == "intact"
    actions = [e["action"] for e in aenv.env.audit.entries if e["tenantId"] == TENANT_A]
    assert "audit.exported" in actions and "audit.verified" in actions


async def test_export_refused_before_approval(aenv):  # noqa: F811
    seeded = await aenv.seed()
    async with aenv.env.client_for(TENANT_A) as client:
        res = await client.get(f"/api/v1/approvals/{seeded['approvalId']}/audit-export")
    assert res.status_code == 409
