"""T077 (US1, US3, US6): one owner approval on `dev` for `t-umkm-busari`, reusing the latest
succeeded campaign run (no new image call). Manual dispatch only: needs `az login`,
services/api/.env from azd and JR_LIVE_TESTS=1 (skipped otherwise). Run
`tests/live/test_campaign_live.py` first; 007 final verdicts must exist for the composed assets."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource

from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID, get_settings
from app.services import Services
from app.tenancy.context import TenantContext

pytestmark = pytest.mark.live
AUDIT = Path(__file__).resolve().parents[4] / "contracts" / "audit"


async def test_owner_approval_seals_records_and_exports_on_dev():
    services = Services.from_cosmos(get_settings())
    try:
        assert services.approval.service is not None, "approval not wired on dev"
        tenant = await services.tenants.system_get_tenant(DEMO_TENANT_ID)
        membership = await services.tenants.system_get_membership(DEMO_TENANT_ID, DEMO_USER_ID)
        ctx = TenantContext.for_member(
            tenant, DEMO_USER_ID, list(membership.roles), True, "live-approval"
        )
        runs = [
            r
            for r in await services.run_repo.list(ctx, limit=50)
            if r.kind == "campaign" and r.state == "succeeded"
        ]
        assert runs, "run tests/live/test_campaign_live.py first"
        view = await services.approval.service.for_run(ctx, runs[0].id)
        assert view["state"] != "not_applicable", view.get("notApplicableReason")
        if view["state"] != "approved":
            assert view["blockedReason"] is None, view["blockedReason"]
            view = await services.approval.service.decide(
                ctx,
                view["approvalId"],
                {
                    "action": "approve_by_export",
                    "method": "zip",
                    "etag": view["etag"],
                    "round": view["round"],
                },
            )
        assert view["state"] == "approved"
        assert all(a["auditRecordId"] for a in view["eligibleAssets"])
        export = await services.approval.viewer.export(ctx, view["approvalId"])
        record_schema = json.loads((AUDIT / "asset-audit-record.v1.schema.json").read_text())
        registry = Registry().with_resource(
            "asset-audit-record.v1.schema.json", Resource.from_contents(record_schema)
        )
        Draft202012Validator(
            json.loads((AUDIT / "audit-export.v1.schema.json").read_text()),
            registry=registry,
            format_checker=FormatChecker(),
        ).validate(export)
        assert export["chain"]["status"] == "intact"
    finally:
        await services.close()
