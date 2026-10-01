"""Seeded email + password sign-in (constitution v2.1.0, 001 FR-005a).

Covers argon2id hashing, constant-work verify, the generic error, the per email and per address
rate limit, the disabled flag, tenant mapping from the stored membership, the operator account
without a tenant, audit entries, and that password sessions are not demo-restricted.
"""

from __future__ import annotations

import pytest

from app.core.config import DEMO_TENANT_ID
from app.tenancy.password import (
    ATTEMPT_LIMIT,
    LoginRateLimiter,
    generate_password,
    hash_password,
    password_user_id,
    verify_password,
)
from tests.conftest import build_env, make_settings

SELLER = "seller@jagarupa.dev"
OPS = "ops@jagarupa.dev"
SELLER_PW = "Seller-pass-0123456789"
OPS_PW = "Ops-pass-0123456789-xyz"


async def _seed(env) -> None:
    await env.services.password_auth.seed_user(
        email=SELLER, password=SELLER_PW, display_name="Bu Sari", tenant_id=DEMO_TENANT_ID
    )
    await env.services.password_auth.seed_user(
        email=OPS, password=OPS_PW, display_name="JagaRupa Ops", tenant_id=None
    )


async def _login(env, email: str, password: str, ip: str | None = "203.0.113.7"):
    async with env.client_for(None, password_user_id(email)) as client:
        return await client.post(
            "/api/v1/auth/password", json={"email": email, "password": password, "clientIp": ip}
        )


def _audits(env) -> list[dict]:
    return [e for e in env.audit.entries if e.get("action") == "auth.password_login"]


# Hashing ---------------------------------------------------------------------------------------


def test_hash_is_argon2id_and_verifies_only_the_right_password():
    hashed = hash_password(SELLER_PW)
    assert hashed.startswith("$argon2id$")
    assert SELLER_PW not in hashed
    assert verify_password(hashed, SELLER_PW)
    assert not verify_password(hashed, SELLER_PW + "x")
    assert not verify_password(None, SELLER_PW)
    assert not verify_password("not-a-hash", SELLER_PW)
    assert hash_password(SELLER_PW) != hashed  # salted


def test_hash_rejects_short_passwords_and_generator_is_strong():
    with pytest.raises(ValueError):
        hash_password("short")
    values = {generate_password(20) for _ in range(20)}
    assert len(values) == 20
    assert all(len(v) == 20 for v in values)


def test_user_id_is_deterministic_and_case_insensitive():
    assert password_user_id(" Seller@JagaRupa.dev ") == password_user_id(SELLER)
    assert password_user_id(SELLER) != password_user_id(OPS)
    assert password_user_id(SELLER).startswith("u-")


# Limiter ---------------------------------------------------------------------------------------


def test_limiter_counts_failures_and_releases_successes():
    now = [0.0]
    limiter = LoginRateLimiter(limit=2, window_s=10, clock=lambda: now[0])
    keys = ["email:a", "ip:1"]
    stamp = limiter.acquire(keys)
    assert stamp is not None
    limiter.release(keys, stamp)  # a success does not count
    assert limiter.acquire(keys) is not None
    assert limiter.acquire(keys) is not None
    assert limiter.acquire(keys) is None
    assert limiter.acquire(["email:b", "ip:1"]) is None  # the address bucket is full
    now[0] = 11
    assert limiter.acquire(keys) is not None


# Endpoint --------------------------------------------------------------------------------------


async def test_seed_stores_only_a_hash_and_is_idempotent(env):
    await _seed(env)
    doc, _ = env.users.users[password_user_id(SELLER)]
    assert doc["provider"] == "password"
    assert doc["passwordHash"].startswith("$argon2id$")
    assert SELLER_PW not in str(doc)
    again = await env.services.password_auth.seed_user(
        email=SELLER, password=SELLER_PW, display_name="Bu Sari", tenant_id=DEMO_TENANT_ID
    )
    assert again.created is False
    membership = await env.tenants.system_get_membership(DEMO_TENANT_ID, password_user_id(SELLER))
    assert membership is not None and membership.roles == ["owner"]


async def test_seller_login_maps_to_the_stored_tenant(env):
    await _seed(env)
    res = await _login(env, SELLER, SELLER_PW)
    assert res.status_code == 200, res.text
    body = res.json()
    assert body == {
        "userId": password_user_id(SELLER),
        "activeTenantId": DEMO_TENANT_ID,
        "email": SELLER,
        "displayName": "Bu Sari",
    }
    assert SELLER_PW not in res.text
    entries = _audits(env)
    assert entries and entries[-1]["after"]["outcome"] == "success"
    assert entries[-1]["tenantId"] == "_platform"


async def test_ops_login_has_no_seller_tenant(env):
    await _seed(env)
    res = await _login(env, OPS, OPS_PW)
    assert res.status_code == 200, res.text
    assert res.json()["activeTenantId"] is None


async def test_wrong_password_and_unknown_email_get_the_same_generic_error(env):
    await _seed(env)
    wrong = await _login(env, SELLER, "Wrong-pass-0123456789")
    unknown = await _login(env, "nobody@jagarupa.dev", "Wrong-pass-0123456789", ip="203.0.113.8")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["code"] == unknown.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]
    failures = [e for e in _audits(env) if e["after"]["outcome"] == "failure"]
    assert len(failures) == 2
    assert all(e["after"]["reason"] == "invalid_credentials" for e in failures)
    assert all("Wrong-pass" not in str(e) and SELLER not in str(e) for e in failures)


async def test_entra_or_demo_user_ids_cannot_use_password_login(env):
    await _seed(env)
    # Header id does not match the typed email.
    async with env.client_for(None, "u-alpha") as client:
        res = await client.post(
            "/api/v1/auth/password", json={"email": SELLER, "password": SELLER_PW}
        )
    assert res.status_code == 401
    # Demo caller.
    async with env.client_for(DEMO_TENANT_ID, password_user_id(SELLER), demo=True) as client:
        res = await client.post(
            "/api/v1/auth/password", json={"email": SELLER, "password": SELLER_PW}
        )
    assert res.status_code == 401 and res.json()["error"]["code"] == "UNAUTHENTICATED"
    # No caller token.
    async with env.client_for(None, password_user_id(SELLER), token=None) as client:
        res = await client.post(
            "/api/v1/auth/password", json={"email": SELLER, "password": SELLER_PW}
        )
    assert res.status_code == 401


async def test_rate_limit_per_email_then_per_address(env):
    await _seed(env)
    for _ in range(ATTEMPT_LIMIT):
        res = await _login(env, SELLER, "Wrong-pass-0123456789", ip="198.51.100.1")
        assert res.status_code == 401
    # Even the right password is refused while the email bucket is full, from any address.
    blocked = await _login(env, SELLER, SELLER_PW, ip="198.51.100.99")
    assert blocked.status_code == 429 and blocked.json()["error"]["code"] == "RATE_LIMITED"
    # The first address is full too: another account from it is refused.
    other = await _login(env, OPS, OPS_PW, ip="198.51.100.1")
    assert other.status_code == 429
    assert any(e["after"].get("reason") == "rate_limited" for e in _audits(env))


async def test_successful_logins_do_not_consume_the_limit(env):
    await _seed(env)
    for _ in range(ATTEMPT_LIMIT + 3):
        res = await _login(env, SELLER, SELLER_PW, ip=None)
        assert res.status_code == 200


async def test_password_session_is_not_demo_restricted(env):
    await _seed(env)
    user_id = password_user_id(SELLER)
    async with env.client_for(DEMO_TENANT_ID, user_id) as client:
        me = await client.get("/api/v1/me")
        assert me.status_code == 200
        assert me.json()["demo"] is False
        assert "settings.update" in me.json()["permissions"]
        # A write a demo session is refused (PATCH settings) succeeds for the password owner.
        res = await client.patch("/api/v1/tenant/settings", json={"locale": "en"})
        assert res.status_code == 200, res.text
    async with env.client_for(DEMO_TENANT_ID, "u-demo", demo=True) as demo:
        refused = await demo.patch("/api/v1/tenant/settings", json={"locale": "id"})
        assert refused.status_code == 403
        assert refused.json()["error"]["code"] == "DEMO_READ_ONLY"


async def test_password_user_cannot_act_for_another_tenant(env):
    await _seed(env)
    async with env.client_for("t-umkm-alpha", password_user_id(SELLER)) as client:
        res = await client.get("/api/v1/me")
    assert res.status_code == 403 and res.json()["error"]["code"] == "TENANT_FORBIDDEN"


async def test_disabled_flag_refuses_with_403():
    env = await build_env(make_settings(password_login_enabled=False))
    try:
        await _seed(env)
        res = await _login(env, SELLER, SELLER_PW)
        assert res.status_code == 403
        assert res.json()["error"]["code"] == "PASSWORD_LOGIN_DISABLED"
        assert _audits(env) == []
    finally:
        await env.services.runs.shutdown()


def test_flag_defaults_on_only_in_development():
    assert make_settings().password_login_on is True
    assert make_settings(app_env="dev").password_login_on is True
    assert make_settings(app_env="production").password_login_on is False
    assert make_settings(app_env="pilot").password_login_on is False
    assert make_settings(app_env="production", password_login_enabled=True).password_login_on
    assert not make_settings(password_login_enabled=False).password_login_on


async def test_ensure_membership_restores_owner_without_touching_the_hash(env):
    await _seed(env)
    user_id = password_user_id(SELLER)
    before = env.users.users[user_id][0]["passwordHash"]
    membership = await env.tenants.system_get_membership(DEMO_TENANT_ID, user_id)
    membership.status = "removed"
    await env.tenants.system_upsert_membership(membership)
    await env.services.password_auth.ensure_membership(email=SELLER, tenant_id=DEMO_TENANT_ID)
    restored = await env.tenants.system_get_membership(DEMO_TENANT_ID, user_id)
    assert restored.status == "active" and restored.roles == ["owner"]
    assert env.users.users[user_id][0]["passwordHash"] == before
