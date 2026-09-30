"""Campaign fixtures: the 001 test app wired with the 003 library, 004 brand and 005 image doubles
plus the campaign doubles (repository, candidate storage, fake agents, fake prompt shield), two
UMKM tenants A and B each with a confirmed brand kit and a product whose cutout is ready.

`campaign_env.services.campaign_deps` is the engine's `CampaignDeps`; the `campaign` run kind is
registered. Agents are `FakeAgents` with responders per role (tests may replace them)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

import pytest

from app.campaign import hooks
from app.campaign.deps import CampaignDeps
from app.campaign.models import StructuredBrief
from app.core.ids import iso
from app.library.models import Cutout
from app.tenancy.context import TenantContext
from app.tenancy.models import Tenant
from tests.brand.conftest import USERS, BrandEnv, _seed, confirmed_kit
from tests.brand.doubles import FakeBrandModel, MemBrandBlobs, MemBrandRepository
from tests.campaign.doubles import (
    FakeAgents,
    FakePromptShield,
    MemCampaignRepository,
    MemCandidateStorage,
    rgba_cutout,
)
from tests.conftest import TENANT_A, TENANT_B, Env, build_env
from tests.doubles import MemImageBlobStore, ScriptedAdapter
from tests.library.ai_fakes import fake_ai
from tests.library.conftest import LibEnv, seed_asset, seed_cluster
from tests.library.doubles import MemBlobStore, MemLibraryRepository, MemSearchIndex


def structured_brief_for(_system: str, _content: Any, _output: Any) -> dict[str, Any]:
    return {
        "schemaVersion": 1,
        "objective": "Promo harga Harbolnas",
        "audience": "Pembeli online",
        "keyMessage": "Sambal pedas lebih hemat",
        "facts": ["pedas level 5", "250 gram"],
        "channels": ["ig_feed_4x5"],
        "languages": ["id"],
        "register": "santai_umkm",
        "risks": [],
    }


def default_agents() -> FakeAgents:
    return FakeAgents({"brief": structured_brief_for})


@dataclass
class CampaignEnv:
    brand_env: BrandEnv
    repo: MemCampaignRepository
    storage: MemCandidateStorage
    agents: FakeAgents
    shield: FakePromptShield
    products: dict[str, dict[str, str]] = field(default_factory=dict)

    @property
    def env(self) -> Env:
        return self.brand_env.env

    @property
    def deps(self) -> CampaignDeps:
        deps = self.env.services.campaign_deps
        assert deps is not None, "campaign engine not wired"
        return deps

    def ctx(self, tenant_id: str = TENANT_A) -> TenantContext:
        tenant = Tenant.model_validate(self.env.tenants.tenants[tenant_id])
        return TenantContext.for_member(tenant, USERS[tenant_id], ["owner"], False, "req-test")

    def client(self, tenant_id: str = TENANT_A):
        return self.env.client_for(tenant_id, USERS[tenant_id])

    def brief(self, tenant_id: str = TENANT_A, **extra: Any) -> dict[str, Any]:
        body: dict[str, Any] = {
            "schemaVersion": 1,
            "productSkuClusterId": self.products[tenant_id]["sku"],
            "goal": "promo",
            "occasion": "harbolnas_12_12",
            "promo": {"type": "price_cut", "normalPriceIdr": 25000, "promoPriceIdr": 20000},
            "priceIdr": 25000,
            "channels": ["ig_feed_4x5"],
            "facts": ["pedas level 5", "250 gram"],
            "languages": ["id"],
        }
        body.update(extra)
        return body


async def seed_product(lib: LibEnv, tenant_id: str, *, cutout: bool = True) -> dict[str, str]:
    asset = await seed_asset(lib, tenant_id, product_name="Sambal Bawang", score=90)
    cluster = await seed_cluster(lib, tenant_id, "Sambal Bawang", [asset])
    ctx = lib.ctx(tenant_id)
    if cutout:
        ref = await lib.blobs.put(
            ctx, "cutouts", f"library/{asset.id}/cutout.png", rgba_cutout(), "image/png"
        )
        found = await lib.repo.get_asset(ctx, asset.id)
        assert found is not None
        record, etag = found
        record.cutout = Cutout(status="ready", foregroundRatio=0.6, file=ref, segmenter="test")
        record.updatedAt = iso()
        await lib.repo.replace_asset(ctx, record, etag)
    return {"sku": cluster.id, "assetId": asset.id}


async def build_campaign_env(agents: FakeAgents | None = None, **extra: Any) -> CampaignEnv:
    brand_repo, brand_blobs, model = MemBrandRepository(), MemBrandBlobs(), FakeBrandModel()
    lib_repo, lib_blobs, search, ai = (
        MemLibraryRepository(),
        MemBlobStore(),
        MemSearchIndex(),
        fake_ai(),
    )
    image_blobs = MemImageBlobStore()
    repo = MemCampaignRepository()
    storage = MemCandidateStorage(image_blobs)
    shield = FakePromptShield()
    agents = agents or default_agents()
    env = await build_env(
        library_repo=lib_repo,
        library_blobs=lib_blobs,
        library_search=search,
        library_ai=ai,
        brand_repo=brand_repo,
        brand_blobs=brand_blobs,
        brand_model=model,
        image_blobs=image_blobs,
        campaign_repo=repo,
        campaign_storage=storage,
        campaign_agents=agents,
        prompt_shield=shield,
        **extra,
    )
    lib = LibEnv(env=env, repo=lib_repo, blobs=lib_blobs, search=search, ai=ai)
    seeded = {TENANT_A: await _seed(lib, TENANT_A), TENANT_B: await _seed(lib, TENANT_B)}
    benv = BrandEnv(lib=lib, repo=brand_repo, blobs=brand_blobs, model=model, seeded=seeded)
    cenv = CampaignEnv(brand_env=benv, repo=repo, storage=storage, agents=agents, shield=shield)
    for tenant_id in (TENANT_A, TENANT_B):
        await confirmed_kit(benv, tenant_id)
        cenv.products[tenant_id] = await seed_product(lib, tenant_id)
    return cenv


@pytest.fixture(autouse=True)
def _reset_campaign_state():
    hooks.reset()
    ScriptedAdapter.scripts = {}
    ScriptedAdapter.calls = []
    yield
    hooks.reset()
    ScriptedAdapter.scripts = {}
    ScriptedAdapter.calls = []


@pytest.fixture
async def campaign_env() -> AsyncIterator[CampaignEnv]:
    cenv = await build_campaign_env()
    yield cenv
    await cenv.env.services.runs.shutdown()


__all__ = [
    "TENANT_A",
    "TENANT_B",
    "CampaignEnv",
    "StructuredBrief",
    "build_campaign_env",
    "default_agents",
    "seed_product",
    "structured_brief_for",
]
