"""Operator audit access (T086, FR-042, FR-050)."""

from __future__ import annotations

from tests.approval.conftest import aenv, approve  # noqa: F401 - fixture
from tests.conftest import TENANT_A, USER_A, demo_client

OPS_USER = "u-ops-mii"


def _ops(aenv, user: str = OPS_USER, flag: str | None = "1"):  # noqa: F811
    extra = {"X-JR-Platform-Ops": flag} if flag else {}
    return aenv.env.client_for(None, user, extra=extra)


async def test_operator_reads_are_audited_and_tenants_are_refused(aenv):  # noqa: F811
    aenv.env.services.settings.platform_ops_allowlist = OPS_USER
    seeded = await approve_seeded(aenv)
    base = f"/api/v1/ops/audit/{TENANT_A}"
    async with _ops(aenv) as client:
        page = (await client.get(f"{base}/records")).json()
        assert page["total"] == 2
        rid = page["items"][0]["recordId"]
        assert (await client.get(f"{base}/records/{rid}")).status_code == 200
        res = await client.get(f"{base}/approvals/{seeded['approvalId']}/audit-export")
        assert res.status_code == 200
        assert (await client.get(f"{base}/chain/verify")).json()["status"] == "intact"
        assert (await client.get("/api/v1/ops/audit/t-umkm-nobody/records")).status_code == 404
    accessed = [
        e
        for e in aenv.env.audit.entries
        if e["tenantId"] == TENANT_A and e["action"] == "audit.ops_accessed"
    ]
    assert len(accessed) == 4 and all(e["actor"] == OPS_USER for e in accessed)

    async with aenv.env.client_for(TENANT_A, USER_A) as client:
        assert (await client.get(f"{base}/records")).status_code == 403
    async with aenv.env.client_for(TENANT_A, USER_A, extra={"X-JR-Platform-Ops": "1"}) as client:
        assert (await client.get(f"{base}/records")).status_code == 403  # not on the allowlist
    async with demo_client(aenv.env) as client:
        assert (await client.get(f"{base}/records")).status_code == 403


async def approve_seeded(aenv):  # noqa: F811
    seeded = await aenv.seed()
    await approve(aenv, seeded)
    return seeded
