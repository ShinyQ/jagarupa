"""Demo allowlist for 010 (T070, FR-053): the demo seller can approve, revise, confirm and read
notifications and audits; operator operations stay refused."""

from __future__ import annotations

from app.tenancy.context import demo_may_write
from tests.approval.conftest import aenv  # noqa: F401 - fixture
from tests.conftest import DEMO_TENANT_ID, DEMO_USER_ID, demo_client


def test_allowlist_paths():
    ap = "ap-01JAPPROVALBUSARI0001"
    assert demo_may_write("POST", f"/api/v1/approvals/{ap}/decisions")
    assert demo_may_write("POST", f"/api/v1/approvals/{ap}/clearances")
    assert demo_may_write("POST", "/api/v1/notifications/read")
    assert not demo_may_write("DELETE", f"/api/v1/approvals/{ap}")


async def test_demo_seller_story(aenv):  # noqa: F811
    seeded = await aenv.seed(tenant_id=DEMO_TENANT_ID, user_id=DEMO_USER_ID)
    ap = seeded["approvalId"]
    async with demo_client(aenv.env) as client:
        view = (await client.get(f"/api/v1/approvals/{ap}")).json()
        res = await client.post(
            f"/api/v1/approvals/{ap}/decisions",
            json={
                "action": "approve_by_export",
                "method": "zip",
                "etag": view["etag"],
                "round": view["round"],
            },
        )
        assert res.status_code == 200, res.text
        assert res.json()["state"] == "approved"
        assert (await client.get(f"/api/v1/approvals/{ap}/audit-export")).status_code == 200
        assert (await client.get("/api/v1/audit/records")).json()["total"] == 2
        assert (
            await client.post("/api/v1/notifications/read", json={"all": True})
        ).status_code == 204
        ops = await client.get(f"/api/v1/ops/audit/{DEMO_TENANT_ID}/records")
        assert ops.status_code == 403
