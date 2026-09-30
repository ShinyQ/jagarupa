"""In-memory doubles for the ingest pipeline tests (test fixtures only, never a runtime mode).

Kept separate from `tests/library/doubles.py` (api-core) so the pipeline tests stay
self-contained. Every method honors the tenant of the passed context.
"""

from __future__ import annotations

import copy
import math
from types import SimpleNamespace
from typing import Any

from app.core.config import SERVICE_ROOT
from app.core.ids import iso, ulid
from app.db.errors import PreconditionFailed
from app.library.config import load_library_config
from app.library.models import FileRef, LibraryAsset, Lineage, SkuClusterDoc
from app.library.ports import AiClients, LibraryDeps, SearchHit
from app.tenancy.audit import AuditWriter
from app.tenancy.context import TenantContext
from app.tenancy.models import Tenant
from tests.doubles import MemAuditRepository


class PipeRepo:
    def __init__(self) -> None:
        self.assets: dict[tuple[str, str], tuple[dict, int]] = {}
        self.clusters: dict[tuple[str, str], tuple[dict, int]] = {}

    # assets
    async def create_asset(self, ctx, asset: LibraryAsset) -> str:
        self.assets[(ctx.tenant_id, asset.id)] = (asset.to_doc(), 1)
        return "1"

    async def get_asset(self, ctx, asset_id):
        got = self.assets.get((ctx.tenant_id, asset_id))
        if got is None:
            return None
        return LibraryAsset.model_validate(copy.deepcopy(got[0])), str(got[1])

    async def replace_asset(self, ctx, asset: LibraryAsset, etag=None) -> str:
        assert asset.tenantId == ctx.tenant_id
        key = (ctx.tenant_id, asset.id)
        current = self.assets.get(key)
        version = current[1] if current else 0
        if etag is not None and str(version) != str(etag):
            raise PreconditionFailed()
        self.assets[key] = (asset.to_doc(), version + 1)
        return str(version + 1)

    async def get_assets(self, ctx, asset_ids):
        out = []
        for asset_id in asset_ids:
            got = await self.get_asset(ctx, asset_id)
            if got is not None:
                out.append(got)
        return out

    def _all(self, ctx) -> list[LibraryAsset]:
        return [
            LibraryAsset.model_validate(copy.deepcopy(doc))
            for (tenant, _), (doc, _) in self.assets.items()
            if tenant == ctx.tenant_id
        ]

    async def list_cluster_members(self, ctx, sku_id):
        return [a for a in self._all(ctx) if a.skuClusterId == sku_id and a.status != "deleted"]

    async def list_duplicate_group(self, ctx, group_id):
        return [
            a for a in self._all(ctx) if a.duplicate.groupId == group_id and a.status != "deleted"
        ]

    # clusters
    async def create_cluster(self, ctx, cluster: SkuClusterDoc) -> str:
        self.clusters[(ctx.tenant_id, cluster.id)] = (cluster.to_doc(), 1)
        return "1"

    async def get_cluster(self, ctx, sku_id):
        got = self.clusters.get((ctx.tenant_id, sku_id))
        if got is None:
            return None
        return SkuClusterDoc.model_validate(copy.deepcopy(got[0])), str(got[1])

    async def replace_cluster(self, ctx, cluster, etag=None) -> str:
        key = (ctx.tenant_id, cluster.id)
        version = self.clusters[key][1]
        if etag is not None and str(version) != str(etag):
            raise PreconditionFailed()
        self.clusters[key] = (cluster.to_doc(), version + 1)
        return str(version + 1)

    async def delete_cluster(self, ctx, sku_id) -> None:
        self.clusters.pop((ctx.tenant_id, sku_id), None)

    async def list_clusters(self, ctx):
        return [
            (SkuClusterDoc.model_validate(copy.deepcopy(doc)), str(v))
            for (tenant, _), (doc, v) in self.clusters.items()
            if tenant == ctx.tenant_id
        ]

    def asset(self, ctx, asset_id) -> LibraryAsset:
        return LibraryAsset.model_validate(copy.deepcopy(self.assets[(ctx.tenant_id, asset_id)][0]))


class PipeBlobs:
    def __init__(self) -> None:
        self.blobs: dict[tuple[str, str], bytes] = {}

    async def put(self, ctx, container, relative, data, mime) -> FileRef:
        name = f"{ctx.tenant_id}/{relative}"
        self.blobs[(container, name)] = data
        return FileRef(container=container, blob=name, mime=mime, bytes=len(data))

    async def get(self, ctx, ref: FileRef) -> bytes:
        assert ref.blob.startswith(f"{ctx.tenant_id}/")
        return self.blobs[(ref.container, ref.blob)]


def _cos(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


class PipeSearch:
    def __init__(self, fail_upsert: bool = False) -> None:
        self.docs: dict[tuple[str, str], dict[str, Any]] = {}
        self.fail_upsert = fail_upsert

    async def upsert(self, ctx, docs) -> None:
        if self.fail_upsert:
            raise RuntimeError("search unavailable")
        for doc in docs:
            assert doc["tenantId"] == ctx.tenant_id
            merged = {**self.docs.get((ctx.tenant_id, doc["id"]), {}), **doc}
            self.docs[(ctx.tenant_id, doc["id"])] = merged

    async def delete(self, ctx, asset_ids) -> None:
        for asset_id in asset_ids:
            self.docs.pop((ctx.tenant_id, asset_id), None)

    async def get_image_vector(self, ctx, asset_id):
        doc = self.docs.get((ctx.tenant_id, asset_id))
        return doc.get("imageVector") if doc else None

    async def knn_image(self, ctx, vector, *, k, categories=(), exclude_ids=()):
        hits = []
        for (tenant, asset_id), doc in self.docs.items():
            if tenant != ctx.tenant_id or asset_id in exclude_ids or not doc.get("imageVector"):
                continue
            if not doc.get("isPrimary") or (categories and doc["category"] not in categories):
                continue
            hits.append(SearchHit(asset_id, _cos(vector, doc["imageVector"])))
        hits.sort(key=lambda h: -h.score)
        return hits[:k]


def tenant_ctx(tenant_id: str = "t-umkm-busari", user_id: str = "u-owner") -> TenantContext:
    tenant = Tenant(tenant_id=tenant_id, display_name=tenant_id)
    return TenantContext.for_member(tenant, user_id, ["owner"], False, "req-1")


def make_deps(ai: AiClients, *, search: PipeSearch | None = None) -> LibraryDeps:
    config = load_library_config(str(SERVICE_ROOT / "config" / "library.yaml"))
    return LibraryDeps(
        settings=SimpleNamespace(),  # type: ignore[arg-type]
        config=config,
        repo=PipeRepo(),  # type: ignore[arg-type]
        blobs=PipeBlobs(),  # type: ignore[arg-type]
        search=search or PipeSearch(),  # type: ignore[arg-type]
        ai=ai,
        audit=AuditWriter(MemAuditRepository()),
    )


async def seed_asset(
    deps: LibraryDeps,
    ctx: TenantContext,
    data: bytes,
    *,
    slot: str = "photo",
    batch_id: str | None = None,
    created_at: str | None = None,
) -> LibraryAsset:
    import hashlib

    asset_id = f"la-{ulid()}"
    batch_id = batch_id or f"lb-{ulid()}"
    now = created_at or iso()
    ref = await deps.blobs.put(
        ctx, "originals", f"library/{asset_id}/original.jpg", data, "image/jpeg"
    )
    asset = LibraryAsset(
        id=asset_id,
        tenantId=ctx.tenant_id,
        slot=slot,  # type: ignore[arg-type]
        fingerprint={"sha256": hashlib.sha256(data).hexdigest()},  # type: ignore[arg-type]
        files={"original": ref},  # type: ignore[arg-type]
        lineage=Lineage(
            batchId=batch_id, uploadedBy=ctx.user_id, fileName="foto.jpg", uploadedAt=now
        ),
        createdAt=now,
        updatedAt=now,
    )
    await deps.repo.create_asset(ctx, asset)
    return asset
