"""Brand fixtures (T020): the 001 test app wired with the 003 library doubles and the brand
doubles, two UMKM tenants A and B with seeded library assets (logo plus products in product
clusters) and helpers that run a real `brand_kit` run through the pipeline with the fake model."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass

import pytest

from app.brand.service import BrandService
from app.tenancy.context import TenantContext
from app.tenancy.models import Tenant
from tests.brand.doubles import FakeBrandModel, MemBrandBlobs, MemBrandRepository
from tests.conftest import TENANT_A, TENANT_B, USER_A, USER_B, Env, build_env, wait_terminal
from tests.library.ai_fakes import fake_ai
from tests.library.conftest import LibEnv, seed_asset, seed_cluster
from tests.library.doubles import MemBlobStore, MemLibraryRepository, MemSearchIndex

USERS = {TENANT_A: USER_A, TENANT_B: USER_B}
COLORS = [(200, 40, 30), (240, 225, 190), (60, 120, 60), (230, 160, 60)]


@dataclass
class BrandEnv:
    lib: LibEnv
    repo: MemBrandRepository
    blobs: MemBrandBlobs
    model: FakeBrandModel
    seeded: dict[str, dict]

    @property
    def env(self) -> Env:
        return self.lib.env

    @property
    def brand(self) -> BrandService:
        assert self.env.services.brand is not None
        return self.env.services.brand

    def ctx(self, tenant_id: str) -> TenantContext:
        tenant = Tenant.model_validate(self.env.tenants.tenants[tenant_id])
        return TenantContext.for_member(tenant, USERS[tenant_id], ["owner"], False, "req-test")

    def client(self, tenant_id: str = TENANT_A):
        return self.env.client_for(tenant_id, USERS[tenant_id])

    def run_input(self, tenant_id: str, **extra) -> dict:
        seeded = self.seeded[tenant_id]
        body = {
            "logoAssetId": seeded["logo"],
            "noLogo": False,
            "productAssetIds": seeded["products"],
            "businessName": "Keripik Bu Sari",
            "answers": {
                "category": "makanan_olahan",
                "channels": ["shopee", "instagram", "whatsapp"],
            },
        }
        body.update(extra)
        return body


async def _seed(lib: LibEnv, tenant_id: str) -> dict:
    logo = await seed_asset(lib, tenant_id, category="logo", product_name=None, color=(150, 20, 20))
    products = []
    for n, color in enumerate(COLORS[:3]):
        asset = await seed_asset(lib, tenant_id, color=color, seed=n, product_name=f"Keripik {n}")
        await seed_cluster(lib, tenant_id, f"Keripik {n}", [asset])
        products.append(asset.id)
    return {"logo": logo.id, "products": products}


@pytest.fixture
async def brand_env() -> AsyncIterator[BrandEnv]:
    repo, blobs, model = MemBrandRepository(), MemBrandBlobs(), FakeBrandModel()
    lib_repo, lib_blobs, search, ai = (
        MemLibraryRepository(),
        MemBlobStore(),
        MemSearchIndex(),
        fake_ai(),
    )
    env = await build_env(
        library_repo=lib_repo,
        library_blobs=lib_blobs,
        library_search=search,
        library_ai=ai,
        brand_repo=repo,
        brand_blobs=blobs,
        brand_model=model,
    )
    lib = LibEnv(env=env, repo=lib_repo, blobs=lib_blobs, search=search, ai=ai)
    seeded = {TENANT_A: await _seed(lib, TENANT_A), TENANT_B: await _seed(lib, TENANT_B)}
    yield BrandEnv(lib=lib, repo=repo, blobs=blobs, model=model, seeded=seeded)
    await env.services.runs.shutdown()


async def start_kit(benv: BrandEnv, tenant_id: str, **extra) -> dict:
    async with benv.client(tenant_id) as client:
        res = await client.post(
            "/api/v1/runs", json={"kind": "brand_kit", "input": benv.run_input(tenant_id, **extra)}
        )
    assert res.status_code == 202, res.text
    run_id = res.json()["runId"]
    return await wait_terminal(benv.env, tenant_id, run_id, timeout=30)


async def draft_of(benv: BrandEnv, tenant_id: str) -> dict:
    async with benv.client(tenant_id) as client:
        res = await client.get("/api/v1/brand/kit/draft")
    assert res.status_code == 200, res.text
    return res.json()


async def confirmed_kit(benv: BrandEnv, tenant_id: str) -> dict:
    run = await start_kit(benv, tenant_id)
    assert run["state"] == "succeeded", run
    draft = await draft_of(benv, tenant_id)
    async with benv.client(tenant_id) as client:
        res = await client.post(
            "/api/v1/brand/kit/draft/confirm", headers={"If-Match": draft["etag"]}
        )
    assert res.status_code == 201, res.text
    return res.json()


__all__ = ["TENANT_A", "TENANT_B", "BrandEnv", "confirmed_kit", "draft_of", "start_kit"]
