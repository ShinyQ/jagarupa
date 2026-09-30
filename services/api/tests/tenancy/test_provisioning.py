"""FR-011a, FR-011b, SC-012: allowlisted first Entra ID sign-in creates exactly one tenant."""

from __future__ import annotations

import asyncio

from app.core.ids import user_id_for
from app.tenancy.allowlist import SellerAllowlist

ISS = "https://login.microsoftonline.com/tid/v2.0"


def _body(sub: str, email: str, verified: bool = True) -> dict:
    return {
        "provider": "entra",
        "issuer": ISS,
        "subject": sub,
        "email": email,
        "emailVerified": verified,
        "displayName": "Sari",
    }


def _resolver(env):
    return env.client_for(tenant_id=None, user_id="u-pending")


def _provisioned(env) -> list[dict]:
    return [t for t in env.tenants.tenants.values() if t["tenantId"].startswith("t-u-")]


async def test_allowlisted_first_sign_in_creates_one_owner_tenant(env):
    async with _resolver(env) as client:
        res = await client.post("/api/v1/identity/resolve", json=_body("s1", "Sari@Example.com"))
        body = res.json()
        assert res.status_code == 200 and body["provisioned"] is True
        assert body["userId"] == user_id_for(ISS, "s1")
        tenant_id = body["activeTenantId"]
        again = (
            await client.post("/api/v1/identity/resolve", json=_body("s1", "sari@example.com"))
        ).json()
        assert again == {**body, "provisioned": False}
    assert [t["tenantId"] for t in _provisioned(env)] == [tenant_id]
    membership = env.tenants.memberships[(tenant_id, body["userId"])]
    assert membership["roles"] == ["owner"] and membership["status"] == "active"
    entries = env.ledger.entries[tenant_id]
    assert [(e["entryType"], e["amount"], e["reason"]) for e in entries] == [
        ("grant", 20, "free_plan_grant")
    ]
    assert any(
        e["action"] == "tenant.created" and e["tenantId"] == tenant_id for e in env.audit.entries
    )
    async with env.client_for(tenant_id, body["userId"]) as seller:
        me = (await seller.get("/api/v1/me")).json()
        assert me["activeTenant"]["plan"] == "free"
        assert (await seller.get("/api/v1/credits")).json()["available"] == 20


async def test_concurrent_first_sign_ins_create_one_tenant(env):
    async with _resolver(env) as client:
        results = await asyncio.gather(
            *[
                client.post("/api/v1/identity/resolve", json=_body("s2", "x@umkm.example"))
                for _ in range(5)
            ]
        )
    bodies = [r.json() for r in results]
    assert len({b["activeTenantId"] for b in bodies}) == 1
    assert sum(b["provisioned"] for b in bodies) == 1
    assert len(_provisioned(env)) == 1


async def test_not_allowlisted_or_unverified_gets_no_tenant(env):
    async with _resolver(env) as client:
        for body in (
            _body("s3", "stranger@elsewhere.test"),
            _body("s4", "sari@example.com", False),
        ):
            res = (await client.post("/api/v1/identity/resolve", json=body)).json()
            assert res["activeTenantId"] is None and res["provisioned"] is False
    assert _provisioned(env) == []


async def test_existing_membership_creates_no_new_tenant(env):
    async with _resolver(env) as client:
        first = (
            await client.post("/api/v1/identity/resolve", json=_body("s5", "sari@example.com"))
        ).json()
        env.services.settings.seller_allowlist = ""
        again = (
            await client.post("/api/v1/identity/resolve", json=_body("s5", "sari@example.com"))
        ).json()
    assert again["activeTenantId"] == first["activeTenantId"]
    assert len(_provisioned(env)) == 1


async def test_demo_resolve_returns_demo_tenant_and_refuses_when_disabled(env):
    body = {
        "provider": "demo",
        "issuer": "demo",
        "subject": "demo",
        "email": "demo@jagarupa.local",
        "emailVerified": True,
        "displayName": "Juri Demo",
    }
    async with env.client_for(tenant_id=None, user_id="u-demo") as client:
        res = (await client.post("/api/v1/identity/resolve", json=body)).json()
        assert res == {"userId": "u-demo", "activeTenantId": "t-umkm-busari", "provisioned": False}
        env.services.settings.demo_login_enabled = False
        refused = await client.post("/api/v1/identity/resolve", json=body)
        assert refused.status_code == 401


def test_allowlist_matching():
    allow = SellerAllowlist.parse(" Sari@Example.com , @UMKM.example ,, bogus ")
    assert allow.allows("sari@example.com", True)
    assert allow.allows("anyone@umkm.example", True)
    assert not allow.allows("anyone@sub.umkm.example", True)
    assert not allow.allows("sari@example.com", False)
    assert not allow.allows("bogus", True)
