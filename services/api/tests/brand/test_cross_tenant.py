"""Cross-tenant negative suite (T038, T044, T048, T052, T057, FR-053, FR-054): tenant A never
reads, edits or references tenant B's brand data; other-tenant ids look missing."""

from __future__ import annotations

import os

import pytest

from app.core.errors import JrError
from tests.brand.conftest import TENANT_A, TENANT_B, confirmed_kit, draft_of, start_kit


async def test_kit_start_with_other_tenant_assets_is_refused(brand_env):
    body = brand_env.run_input(TENANT_A)
    body["productAssetIds"] = brand_env.seeded[TENANT_B]["products"]
    async with brand_env.client(TENANT_A) as client:
        res = await client.post("/api/v1/runs", json={"kind": "brand_kit", "input": body})
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "BRANDKIT_INPUT_INELIGIBLE"
    body = brand_env.run_input(TENANT_A, logoAssetId=brand_env.seeded[TENANT_B]["logo"])
    async with brand_env.client(TENANT_A) as client:
        res = await client.post("/api/v1/runs", json={"kind": "brand_kit", "input": body})
    assert res.status_code == 422


async def test_suggestions_draft_and_run_events_stay_in_tenant(brand_env):
    run_b = await start_kit(brand_env, TENANT_B)
    draft_b = await draft_of(brand_env, TENANT_B)
    async with brand_env.client(TENANT_A) as client:
        sugg = (await client.get("/api/v1/brand/kit/suggestions")).json()
        b_ids = set(brand_env.seeded[TENANT_B]["products"]) | {brand_env.seeded[TENANT_B]["logo"]}
        assert not b_ids & {*sugg["productAssetIds"], sugg["logoAssetId"]}
        assert not b_ids & {c["assetId"] for c in sugg["candidates"]["products"]}
        assert (await client.get("/api/v1/brand/kit/draft")).status_code == 404
        assert (await client.get(f"/api/v1/runs/{run_b['id']}/events")).status_code == 404
        status = (await client.get("/api/v1/brand")).json()
        assert status["brandId"] != draft_b["brandId"]
    for blob in brand_env.blobs.of(TENANT_A):
        assert TENANT_B not in blob


async def test_draft_mutations_cannot_reach_other_tenant(brand_env):
    await start_kit(brand_env, TENANT_B)
    draft_b = await draft_of(brand_env, TENANT_B)
    headers = {"If-Match": draft_b["etag"]}
    async with brand_env.client(TENANT_A) as client:
        assert (
            await client.patch("/api/v1/brand/kit/draft", json={"name": "x"}, headers=headers)
        ).status_code == 404
        assert (
            await client.post("/api/v1/brand/kit/draft/confirm", headers=headers)
        ).status_code == 404
        assert (await client.delete("/api/v1/brand/kit/draft", headers=headers)).status_code == 404
    again = await draft_of(brand_env, TENANT_B)
    assert again["etag"] == draft_b["etag"]


async def test_versions_brandbook_rollback_and_resolve_are_isolated(brand_env):
    await confirmed_kit(brand_env, TENANT_B)
    async with brand_env.client(TENANT_A) as client:
        assert (await client.get("/api/v1/brand/kit/versions")).json()["items"] == []
        assert (await client.get("/api/v1/brand/kit/versions/1")).status_code == 404
        assert (await client.get("/api/v1/brand/kit/versions/1/brandbook")).status_code == 404
        assert (await client.post("/api/v1/brand/kit/versions/1/rollback")).status_code == 404
        res = await client.get("/api/v1/brand/resolved")
        assert res.status_code == 404 and res.json()["error"]["code"] == "BRAND_KIT_NONE"
        assert (await client.get("/api/v1/brand/resolved?version=1")).status_code == 404
    assert await brand_env.brand.resolve(brand_env.ctx(TENANT_A)) is None
    assert await brand_env.brand.resolve(brand_env.ctx(TENANT_A), version=1) is None
    resolved_b = await brand_env.brand.resolve(brand_env.ctx(TENANT_B))
    assert resolved_b is not None and "tenantId" not in str(resolved_b)


async def test_resolve_refuses_context_mismatch(brand_env):
    await confirmed_kit(brand_env, TENANT_B)
    ctx_a = brand_env.ctx(TENANT_A)
    # A repository that leaks another tenant's brand must never be trusted by resolve.
    real = brand_env.repo.get_brand

    async def leaky(ctx):
        return await real(brand_env.ctx(TENANT_B))

    brand_env.repo.get_brand = leaky
    try:
        with pytest.raises(JrError):
            await brand_env.brand.resolve(ctx_a)
    finally:
        brand_env.repo.get_brand = real


async def test_regulated_profile_is_isolated(brand_env):
    ctx_b = brand_env.ctx(TENANT_B)
    skus_b = [c.id for c, _ in await brand_env.lib.repo.list_clusters(ctx_b)]
    photo_b = brand_env.seeded[TENANT_B]["products"][0]
    cert = {
        "number": "ID3211000012345678",
        "issuer": "BPJPH",
        "expiresAt": "2030-01-01",
        "skuClusterIds": skus_b[:1],
    }
    async with brand_env.client(TENANT_A) as client:
        view = (await client.get("/api/v1/brand/regulated")).json()
        assert not set(skus_b) & {p["skuClusterId"] for p in view["products"]}
        res = await client.put(
            "/api/v1/brand/regulated",
            json={"halalCertificates": [cert], "registrations": [], "attestation": True},
            headers={"If-Match": view["etag"]},
        )
        assert res.status_code == 422 and res.json()["error"]["code"] == "REGULATED_FORMAT_INVALID"
        ctx_a = brand_env.ctx(TENANT_A)
        skus_a = [c.id for c, _ in await brand_env.lib.repo.list_clusters(ctx_a)]
        cert_a = {**cert, "skuClusterIds": skus_a[:1], "photoAssetId": photo_b}
        res = await client.put(
            "/api/v1/brand/regulated",
            json={"halalCertificates": [cert_a], "registrations": [], "attestation": True},
            headers={"If-Match": view["etag"]},
        )
        assert res.status_code == 422
        paths = [i["path"] for i in res.json()["error"]["details"]["items"]]
        assert any("photoAssetId" in p for p in paths)
    async with brand_env.client(TENANT_B) as client:
        view_b = (await client.get("/api/v1/brand/regulated")).json()
        assert view_b["revision"] == 0


async def test_regulated_save_and_demo_refusal(brand_env):
    ctx_a = brand_env.ctx(TENANT_A)
    skus = [c.id for c, _ in await brand_env.lib.repo.list_clusters(ctx_a)]
    body = {
        "halalCertificates": [
            {
                "number": "ID3211000012345678",
                "issuer": "BPJPH",
                "expiresAt": "2030-01-01",
                "skuClusterIds": skus[:1],
            }
        ],
        "registrations": [
            {"skuClusterId": skus[1], "type": "PIRT", "number": "P-IRT No. 213320101234526"}
        ],
        "attestation": True,
    }
    async with brand_env.client(TENANT_A) as client:
        view = (await client.get("/api/v1/brand/regulated")).json()
        res = await client.put(
            "/api/v1/brand/regulated",
            json={**body, "attestation": False},
            headers={"If-Match": view["etag"]},
        )
        assert res.json()["error"]["code"] == "REGULATED_ATTESTATION_REQUIRED"
        res = await client.put(
            "/api/v1/brand/regulated", json=body, headers={"If-Match": view["etag"]}
        )
        assert res.status_code == 200, res.text
        saved = res.json()
        assert saved["revision"] == 1 and saved["registrations"][0]["number"] == "213320101234526"
        halal = {p["skuClusterId"]: p["halal"]["status"] for p in saved["products"]}
        assert halal[skus[0]] == "valid" and halal[skus[1]] == "none"
        stale = await client.put(
            "/api/v1/brand/regulated", json=body, headers={"If-Match": view["etag"]}
        )
        assert stale.status_code == 412
    from tests.conftest import demo_client

    async with demo_client(brand_env.env) as client:
        res = await client.put("/api/v1/brand/regulated", json=body, headers={"If-Match": "0"})
        assert res.status_code == 403 and res.json()["error"]["code"] == "DEMO_READ_ONLY"


@pytest.mark.live
async def test_live_resolve_is_isolated_on_dev():  # pragma: no cover - runs on main/manual only
    """Live variant against `dev` with two pilot test tenants (JR_LIVE_TENANT_A/B)."""
    from app.core.config import get_settings
    from app.services import Services
    from app.tenancy.context import TenantContext

    services = Services.from_cosmos(get_settings())
    try:
        tenants = [os.environ["JR_LIVE_TENANT_A"], os.environ["JR_LIVE_TENANT_B"]]
        resolved = {}
        for tenant_id in tenants:
            tenant = await services.tenants.system_get_tenant(tenant_id)
            assert tenant is not None
            resolved[tenant_id] = await services.brand.resolve(TenantContext.system_for(tenant))
        a, b = (resolved[t] for t in tenants)
        if a and b:
            assert a["brandId"] != b["brandId"]
    finally:
        await services.close()
