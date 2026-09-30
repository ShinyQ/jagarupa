"""Ports of the library slice: the interfaces the service and the ingest pipeline depend on.

Production adapters: `repository.py` (Cosmos `assets`), `storage.py` (Blob, 001 path helper),
`search/client.py` (AI Search `assets-idx`), `ai/*` (Content Safety, `chat`, Vision, `embed`,
rembg). Test doubles of the same protocols live only in `services/api/tests` (constitution XIII).

Every tenant-owned operation takes the `TenantContext`; implementations derive the partition key,
blob prefix and search filter from it and never from arguments.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Protocol

from app.library.models import (
    FileRef,
    IngestUsage,
    LibraryAsset,
    LibraryBatch,
    SkuClusterDoc,
)

if TYPE_CHECKING:
    from PIL import Image

    from app.core.config import Settings
    from app.library.config import LibraryConfig
    from app.library.search.query_builder import LibrarySearchQuery
    from app.tenancy.audit import AuditWriter
    from app.tenancy.context import TenantContext


# Record store --------------------------------------------------------------------------------


@dataclass(frozen=True)
class AssetFilter:
    """List filters (openapi `listLibraryAssets`); all optional and combined with AND."""

    categories: tuple[str, ...] = ()
    sku_cluster_id: str | None = None
    quality_band: str | None = None
    cutout_status: str | None = None
    people: bool | None = None
    consent: str | None = None
    status: str | None = None
    include_duplicates: bool = False


class LibraryRepository(Protocol):
    """Cosmos `assets` (HPK `/tenantId,/id`). ETags are opaque strings; a stale `etag` raises
    `app.db.errors.PreconditionFailed`. Deleted assets are tombstones (`status == deleted`) and
    are excluded from every list and count unless stated otherwise."""

    async def create_asset(self, ctx: TenantContext, asset: LibraryAsset) -> str: ...

    async def get_asset(self, ctx: TenantContext, asset_id: str) -> tuple[LibraryAsset, str] | None:
        """Returns tombstones too; callers decide."""

    async def replace_asset(
        self, ctx: TenantContext, asset: LibraryAsset, etag: str | None = None
    ) -> str:
        """Replace; when `etag` is given the write is conditional (If-Match)."""

    async def remove_asset(self, ctx: TenantContext, asset_id: str) -> None:
        """Hard remove (never-committed uploads only; deletes keep a tombstone)."""

    async def list_assets(
        self, ctx: TenantContext, flt: AssetFilter, cursor: str | None, limit: int
    ) -> tuple[list[tuple[LibraryAsset, str]], str | None]:
        """Newest first; returns (items, next cursor)."""

    async def group_counts(
        self, ctx: TenantContext, flt: AssetFilter, field: str
    ) -> dict[str, int]:
        """Counts of listed assets per `category` or `skuClusterId` (grid group headers)."""

    async def get_assets(
        self, ctx: TenantContext, asset_ids: list[str]
    ) -> list[tuple[LibraryAsset, str]]:
        """Point reads; unknown or other-tenant ids are silently absent."""

    async def find_by_sha256(self, ctx: TenantContext, sha256: str) -> LibraryAsset | None:
        """Non-deleted asset of the tenant with this content hash (FR-020)."""

    async def count_active(self, ctx: TenantContext) -> int: ...

    async def count_created_since(self, ctx: TenantContext, since_iso: str) -> int: ...

    async def list_cluster_members(self, ctx: TenantContext, sku_id: str) -> list[LibraryAsset]: ...

    async def list_duplicate_group(
        self, ctx: TenantContext, group_id: str
    ) -> list[LibraryAsset]: ...

    async def list_for_reconcile(self, ctx: TenantContext) -> list[LibraryAsset]:
        """Assets with indexState stale, purgeState pending, embeddings.image pending,
        quarantined, processing, or uploaded with a linked run (reconciler)."""

    async def create_cluster(self, ctx: TenantContext, cluster: SkuClusterDoc) -> str: ...

    async def get_cluster(
        self, ctx: TenantContext, sku_id: str
    ) -> tuple[SkuClusterDoc, str] | None: ...

    async def replace_cluster(
        self, ctx: TenantContext, cluster: SkuClusterDoc, etag: str | None = None
    ) -> str: ...

    async def delete_cluster(self, ctx: TenantContext, sku_id: str) -> None: ...

    async def list_clusters(self, ctx: TenantContext) -> list[tuple[SkuClusterDoc, str]]: ...

    async def create_batch(self, ctx: TenantContext, batch: LibraryBatch) -> str: ...

    async def get_batch(
        self, ctx: TenantContext, batch_id: str
    ) -> tuple[LibraryBatch, str] | None: ...

    async def replace_batch(
        self, ctx: TenantContext, batch: LibraryBatch, etag: str | None = None
    ) -> str: ...

    async def list_batches(self, ctx: TenantContext) -> list[LibraryBatch]: ...

    async def delete_batch(self, ctx: TenantContext, batch_id: str) -> None: ...

    async def system_tenants_with_library(self) -> list[str]:
        """Tenant ids that own library documents (reconciler only; the one place that reads
        across partitions, returning ids only)."""


# Blob storage --------------------------------------------------------------------------------


class LibraryBlobStore(Protocol):
    """Containers `originals`, `library`, `cutouts`; names `<tenantId>/library/<assetId>/...`
    resolved with `app.tenancy.blob_paths.resolve`."""

    async def put(
        self, ctx: TenantContext, container: str, relative: str, data: bytes, mime: str
    ) -> FileRef:
        """`relative` is `library/<assetId>/<name>`; returns the stored reference."""

    async def get(self, ctx: TenantContext, ref: FileRef) -> bytes:
        """Raises NOT_FOUND unless the blob is under the tenant prefix."""

    async def delete_asset_files(self, ctx: TenantContext, asset_id: str) -> int:
        """Delete every blob under `<tenantId>/library/<assetId>/` in the three containers."""

    async def read_link(self, ctx: TenantContext, ref: FileRef, minutes: int = 15) -> str:
        """Per-blob read-only link (user delegation SAS), at most 15 minutes."""


# Search index --------------------------------------------------------------------------------


@dataclass(frozen=True)
class SearchHit:
    asset_id: str
    score: float


@dataclass
class SearchPage:
    hits: list[SearchHit]
    facets: dict[str, dict[str, int]] = field(default_factory=dict)


class LibrarySearchIndex(Protocol):
    """AI Search `assets-idx`, documents of `kind: library`. Every query is built by
    `LibrarySearchQuery` (tenant filter always injected)."""

    async def upsert(self, ctx: TenantContext, docs: list[dict[str, Any]]) -> None:
        """Push documents; every doc must carry `tenantId == ctx.tenant_id`."""

    async def delete(self, ctx: TenantContext, asset_ids: list[str]) -> None: ...

    async def get_image_vector(self, ctx: TenantContext, asset_id: str) -> list[float] | None:
        """Key lookup; returns None when missing or when the doc is not the tenant's."""

    async def knn_image(
        self,
        ctx: TenantContext,
        vector: list[float],
        *,
        k: int,
        categories: tuple[str, ...] = (),
        exclude_ids: tuple[str, ...] = (),
    ) -> list[SearchHit]:
        """Tenant's primary library docs nearest to `vector`; `score` is cosine similarity."""

    async def query(self, ctx: TenantContext, query: LibrarySearchQuery) -> SearchPage: ...


# AI adapters (ingest) ------------------------------------------------------------------------


@dataclass
class SafetyResult:
    max_severity: int
    categories: list[str]


class SafetyScreen(Protocol):
    api_version: str

    async def analyze(self, image: bytes) -> SafetyResult:
        """Content Safety image analysis; raises on failure (caller retries, then fails closed)."""


@dataclass
class Verbalization:
    """`data` validates against `contracts/library/verbalization.v1.schema.json`."""

    data: dict[str, Any]
    deployment: str
    model: str
    effort: str
    fallback_used: bool = False
    usage: IngestUsage = field(default_factory=IngestUsage)


class Verbalizer(Protocol):
    async def describe(self, image_jpeg: bytes, *, slot: str, user: str) -> Verbalization:
        """One structured call on `chat` (fallback `chat-fallback`); `user` is
        `<tenantId>:<runId>`. Raises when both deployments fail."""


class ImageEmbedder(Protocol):
    model_version: str

    async def embed_image(self, image: bytes) -> list[float]:
        """Azure Vision multimodal 4.0, 1024 dims."""


class TextEmbedder(Protocol):
    model: str

    async def embed_text(self, text: str) -> list[float]:
        """`embed` deployment (text-embedding-3-large), 3072 dims."""


class Segmenter(Protocol):
    name: str

    async def mask(self, image: Image.Image) -> Image.Image:
        """Foreground mask (mode `L`, same size as `image`); CPU, bounded concurrency."""


@dataclass
class AiClients:
    safety: SafetyScreen
    verbalizer: Verbalizer
    image_embedder: ImageEmbedder
    text_embedder: TextEmbedder
    segmenter: Segmenter


# Composition ---------------------------------------------------------------------------------


@dataclass
class LibraryDeps:
    """Everything the library service, the ingest workflow and the reconciler need."""

    settings: Settings
    config: LibraryConfig
    repo: LibraryRepository
    blobs: LibraryBlobStore
    search: LibrarySearchIndex
    ai: AiClients
    audit: AuditWriter
