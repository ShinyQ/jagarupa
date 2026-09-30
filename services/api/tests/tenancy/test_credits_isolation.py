"""T082: tenant A cannot read tenant B balance or entries."""

from __future__ import annotations

from tests.conftest import TENANT_A, TENANT_B, USER_B


async def test_credit_summary_is_tenant_scoped(env):
    await env.services.ledger.grant(env.ctx(TENANT_B), 77, "test_grant")
    async with env.client_for(extra={"X-Tenant-Id": TENANT_B}) as a:
        body = (await a.get("/api/v1/credits", params={"tenantId": TENANT_B})).json()
    assert body["available"] == 20
    assert all(e["amount"] != 77 for e in body["recent"])
    async with env.client_for(TENANT_B, USER_B) as b:
        assert (await b.get("/api/v1/credits")).json()["available"] == 97
    assert all(e["tenantId"] == TENANT_A for e in env.ledger.entries[TENANT_A])
