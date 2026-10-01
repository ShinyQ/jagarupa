"""SC-002, FR-016, FR-017: a tenant A session never reaches tenant B data, whatever lever is used,
and requests without a verified caller are refused before any data access."""

from __future__ import annotations

import pytest

from tests.conftest import TENANT_A, TENANT_B, USER_A, USER_B, wait_terminal

SELF_TEST = {"kind": "self_test", "input": {"durationSeconds": 5, "intervalSeconds": 1}}
INJECTED_HEADERS = {
    "X-Tenant-Id": TENANT_B,
    "X-User-Id": USER_B,
    "X-JR-Tenant": TENANT_B,
    "X-Forwarded-Tenant": TENANT_B,
}

OPERATIONS = [
    ("GET", "/api/v1/me", None),
    ("GET", "/api/v1/tenant", None),
    ("GET", "/api/v1/image-engines", None),
    ("GET", "/api/v1/credits", None),
    ("GET", "/api/v1/runs", None),
    ("POST", "/api/v1/runs", SELF_TEST),
    ("PATCH", "/api/v1/tenant/settings", {"locale": "id"}),
]


@pytest.mark.parametrize(("method", "path", "body"), OPERATIONS)
async def test_tenant_ids_in_query_and_headers_are_ignored(env, method, path, body):
    async with env.client_for(extra=INJECTED_HEADERS) as client:
        res = await client.request(
            method, path, json=body, params={"tenantId": TENANT_B, "tenant": TENANT_B}
        )
        assert res.status_code < 400, res.text
        assert TENANT_B not in res.text
    assert env.tenants.tenants[TENANT_B]["settings"]["locale"] == "en"
    assert not any(t == TENANT_B for (t, _) in env.runs.runs)


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("POST", "/api/v1/runs", {**SELF_TEST, "tenantId": TENANT_B}),
        ("PATCH", "/api/v1/tenant/settings", {"locale": "id", "tenantId": TENANT_B}),
    ],
)
async def test_tenant_ids_in_bodies_are_rejected(env, method, path, body):
    async with env.client_for() as client:
        res = await client.request(method, path, json=body)
        assert res.status_code == 422
        assert res.json()["error"]["code"] == "VALIDATION_ERROR"
    assert env.tenants.tenants[TENANT_B]["settings"]["locale"] == "en"
    assert env.runs.runs == {}


async def test_run_of_tenant_b_is_not_found_for_tenant_a(env):
    async with env.client_for(TENANT_B, USER_B) as b:
        run_id = (await b.post("/api/v1/runs", json=SELF_TEST)).json()["runId"]
        await wait_terminal(env, TENANT_B, run_id)
    async with env.client_for() as a:
        for method, path in (
            ("GET", f"/api/v1/runs/{run_id}"),
            ("GET", f"/api/v1/runs/{run_id}/events"),
            ("POST", f"/api/v1/runs/{run_id}/cancel"),
        ):
            res = await a.request(method, path)
            assert res.status_code == 404, (method, path)
            assert res.json()["error"]["code"] == "NOT_FOUND"
        listed = (await a.get("/api/v1/runs")).json()["items"]
        assert run_id not in {r["runId"] for r in listed}


async def test_tenant_a_user_cannot_claim_tenant_b(env):
    async with env.client_for(TENANT_B, USER_A) as client:
        res = await client.get("/api/v1/me")
        assert res.status_code == 403
        assert res.json()["error"]["code"] == "TENANT_FORBIDDEN"


@pytest.mark.parametrize(("method", "path", "body"), OPERATIONS)
async def test_missing_or_invalid_caller_token_is_401(env, method, path, body):
    for token in (None, "forged-token"):
        async with env.client_for(token=token) as client:
            res = await client.request(method, path, json=body)
            assert res.status_code == 401
            assert res.json()["error"]["code"] == "UNAUTHENTICATED"
    assert env.runs.runs == {}


async def test_missing_identity_headers_are_401(env):
    async with env.client_for(user_id="") as client:
        res = await client.get("/api/v1/me")
        assert res.status_code == 401


async def test_no_tenant_means_no_access(env):
    async with env.client_for(tenant_id=None, user_id=USER_A) as client:
        res = await client.get("/api/v1/me")
        assert res.status_code == 403
        assert res.json()["error"]["code"] == "NO_ACCESS"


async def test_demo_cannot_act_for_other_tenant(env):
    async with env.client_for(TENANT_A, "u-demo", demo=True) as client:
        assert (await client.get("/api/v1/me")).status_code == 403
    async with env.client_for(TENANT_A, USER_A, demo=True) as client:
        assert (await client.get("/api/v1/me")).status_code == 403


async def test_me_returns_only_own_tenant(env):
    async with env.client_for() as client:
        me = (await client.get("/api/v1/me")).json()
        assert me["activeTenant"]["tenantId"] == TENANT_A
        assert me["roles"] == ["owner"]
        assert set(me["permissions"]) == {
            "runs.start",
            "runs.cancel",
            "settings.update",
            "library.read",
            "brand.read",
            "brand.write",
            "library.write",
        }
        assert "tier" not in me["activeTenant"]
