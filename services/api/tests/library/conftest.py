"""Library fixtures: the 001 test app (`tests.conftest.build_env`) wired with library doubles and
the deterministic AI fakes, two UMKM tenants A and B plus the demo tenant, and helpers that
upload through the HTTP api or seed processed assets directly (independent of the pipeline)."""

from __future__ import annotations

import hashlib
from collections.abc import AsyncIterator
from dataclasses import dataclass

import pytest

from app.core.ids import iso, ulid
from app.library.models import (
    Description,
    Duplicate,
    Fingerprint,
    LibraryAsset,
    Lineage,
    People,
    Quality,
    Safety,
    SkuClusterDoc,
)
from app.library.ports import AiClients
from app.library.search.documents import build_document, embedding_text
from app.library.service import LibraryService
from app.tenancy.context import TenantContext
from app.tenancy.models import Tenant
from tests.conftest import TENANT_A, TENANT_B, USER_A, USER_B, Env, build_env
from tests.library.ai_fakes import fake_ai, make_jpeg
from tests.library.doubles import MemBlobStore, MemLibraryRepository, MemSearchIndex

USERS = {TENANT_A: USER_A, TENANT_B: USER_B}


@dataclass
class LibEnv:
    env: Env
    repo: MemLibraryRepository
    blobs: MemBlobStore
    search: MemSearchIndex
    ai: AiClients

    @property
    def library(self) -> LibraryService:
        assert self.env.services.library is not None
        return self.env.services.library

    def ctx(self, tenant_id: str, *, demo: bool = False) -> TenantContext:
        from app.core.config import DEMO_USER_ID

        tenant = Tenant.model_validate(self.env.tenants.tenants[tenant_id])
        user = DEMO_USER_ID if demo else USERS.get(tenant_id, "u-test")
        return TenantContext.for_member(tenant, user, ["owner"], demo, "req-test")

    def client(self, tenant_id: str = TENANT_A):
        return self.env.client_for(tenant_id, USERS[tenant_id])


@pytest.fixture
async def lib_env() -> AsyncIterator[LibEnv]:
    repo, blobs, search, ai = MemLibraryRepository(), MemBlobStore(), MemSearchIndex(), fake_ai()
    env = await build_env(
        library_repo=repo, library_blobs=blobs, library_search=search, library_ai=ai
    )
    yield LibEnv(env=env, repo=repo, blobs=blobs, search=search, ai=ai)
    await env.services.runs.shutdown()


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


async def upload(client, images: list[bytes], *, slot: str = "photo", commit: bool = True) -> dict:
    """Declare, upload and (optionally) commit a batch through the HTTP api."""
    files = [
        {
            "clientId": f"c{i}",
            "fileName": f"foto-{i}.jpg",
            "mime": "image/jpeg",
            "bytes": len(data),
            "sha256": sha(data),
            "slot": slot,
        }
        for i, data in enumerate(images)
    ]
    res = await client.post("/api/v1/library/batches", json={"files": files})
    assert res.status_code == 201, res.text
    batch = res.json()
    by_client = {item["clientId"]: item for item in batch["items"]}
    asset_ids = []
    for i, data in enumerate(images):
        item = by_client[f"c{i}"]
        if item["action"] != "upload":
            continue
        put = await client.put(
            f"/api/v1/library/batches/{batch['batchId']}/files/{item['assetId']}",
            content=data,
            headers={"Content-Type": "image/jpeg"},
        )
        assert put.status_code == 204, put.text
        asset_ids.append(item["assetId"])
    out = {"batchId": batch["batchId"], "assetIds": asset_ids, "items": batch["items"]}
    if commit and asset_ids:
        res = await client.post(f"/api/v1/library/batches/{batch['batchId']}/commit")
        assert res.status_code == 202, res.text
        out["runId"] = res.json()["runId"]
    return out


async def seed_asset(
    lib: LibEnv,
    tenant_id: str,
    *,
    category: str = "product",
    status: str = "ready",
    consent: str = "not_applicable",
    people: int = 0,
    safety: str = "pass",
    is_primary: bool = True,
    group_id: str | None = None,
    primary_id: str | None = None,
    sku: str | None = None,
    product_name: str | None = "Sambal Bawang",
    color: tuple[int, int, int] = (200, 40, 30),
    seed: int = 0,
    score: int = 80,
    index: bool = True,
) -> LibraryAsset:
    """A processed asset written straight into the doubles (record, blobs, index document)."""
    ctx = lib.ctx(tenant_id)
    asset_id = f"la-{ulid()}"
    image = make_jpeg(color=color, size=(320, 400), seed=seed)
    now = iso()
    asset = LibraryAsset(
        id=asset_id,
        tenantId=tenant_id,
        status=status,  # type: ignore[arg-type]
        category=category,  # type: ignore[arg-type]
        skuClusterId=sku,
        productName=product_name,
        description=Description(
            captionId="Botol sambal di meja kayu.",
            captionEn="A jar of chili sauce.",
            tags=["sambal"],
        ),
        quality=Quality(score=score, band="good", blur=80, exposure=80, resolution=80, framing=80),
        fingerprint=Fingerprint(sha256=sha(image + asset_id.encode())),
        duplicate=Duplicate(groupId=group_id, isPrimary=is_primary, primaryId=primary_id),
        people=People(count=people, consent=consent),  # type: ignore[arg-type]
        safety=Safety(status=safety),  # type: ignore[arg-type]
        lineage=Lineage(
            batchId=f"lb-{ulid()}",
            runIds=[f"r-{ulid()}"],
            uploadedBy=USERS.get(tenant_id, "u-demo"),
            fileName="seed.jpg",
            uploadedAt=now,
        ),
        indexState="current" if index else "none",
        createdAt=now,
        updatedAt=now,
        processedAt=now,
    )
    asset.files.original = await lib.blobs.put(
        ctx, "originals", f"library/{asset_id}/original.jpg", image, "image/jpeg"
    )
    asset.files.working = await lib.blobs.put(
        ctx, "library", f"library/{asset_id}/working.jpg", image, "image/jpeg"
    )
    asset.files.thumb = await lib.blobs.put(
        ctx, "library", f"library/{asset_id}/thumb.webp", image, "image/webp"
    )
    asset.embeddings.image = "ok"
    asset.embeddings.text = "ok"
    await lib.repo.create_asset(ctx, asset)
    if index:
        # Index documents are written even for non-indexable test assets so that the service's
        # record re-check (defense in depth) is exercised.
        doc = build_document(
            asset,
            text_vector=await lib.ai.text_embedder.embed_text(embedding_text(asset)),
            image_vector=await lib.ai.image_embedder.embed_image(image),
        )
        await lib.search.upsert(ctx, [doc])
    return asset


async def seed_cluster(
    lib: LibEnv, tenant_id: str, name: str, members: list[LibraryAsset]
) -> SkuClusterDoc:
    ctx = lib.ctx(tenant_id)
    now = iso()
    cluster = SkuClusterDoc(
        id=f"sku-{ulid()}",
        tenantId=tenant_id,
        name=name,
        coverAssetId=members[0].id if members else None,
        memberCount=len(members),
        createdAt=now,
        updatedAt=now,
    )
    await lib.repo.create_cluster(ctx, cluster)
    for member in members:
        found = await lib.repo.get_asset(ctx, member.id)
        assert found is not None
        record, etag = found
        record.skuClusterId = cluster.id
        await lib.repo.replace_asset(ctx, record, etag)
        member.skuClusterId = cluster.id
    return cluster


__all__ = [
    "TENANT_A",
    "TENANT_B",
    "LibEnv",
    "seed_asset",
    "seed_cluster",
    "sha",
    "upload",
]
