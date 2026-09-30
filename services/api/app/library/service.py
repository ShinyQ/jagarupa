"""Library service (feature 003): upload batches, list and search, edits, products, duplicates,
consent, safety confirmation, delete and the stable `find_similar` function.

Every operation takes the `TenantContext` first and uses only `ctx.tenant_id` (repository
partition, blob prefix, injected search filter). Other-tenant ids behave exactly like unknown ids
(404 NOT_FOUND). Records are the source of truth; index updates follow each record write inline
and fall back to `indexState: stale` for the reconciler (research R11).
"""

from __future__ import annotations

import functools
import hashlib
import io
import logging
from collections import Counter
from collections.abc import Awaitable, Callable, Iterable
from datetime import timedelta
from typing import Any, TypeVar

from app.core.errors import JrError
from app.core.ids import iso, ulid, utcnow
from app.core.telemetry import span
from app.db.errors import PreconditionFailed
from app.library.lifecycle import is_stuck_candidate, latest_run_finished
from app.library.limits import (
    check_batch,
    check_caps,
    check_file,
    normalize_mime,
    usage,
    window_start,
)
from app.library.models import (
    CATEGORIES,
    AssetGroup,
    AssetPage,
    BatchItem,
    BatchItemResult,
    BatchView,
    ConsentRequest,
    CreateBatchRequest,
    Description,
    Duplicate,
    DuplicateGroup,
    DuplicateOverrideRequest,
    Failure,
    Fingerprint,
    IngestAccepted,
    LibraryAsset,
    LibraryAssetSummary,
    LibraryAssetView,
    LibraryBatch,
    LibraryIngestInput,
    LibraryLimits,
    Lineage,
    MergeRequest,
    SimilarResult,
    SkuCluster,
    SkuClusterDoc,
    SkuList,
    SplitRequest,
    UpdateAssetRequest,
    UpdateSkuRequest,
)
from app.library.permissions import LIBRARY_WRITE, can_edit, require_read, require_write
from app.library.ports import AssetFilter, LibraryDeps, SearchHit
from app.library.search.documents import build_document, embedding_text, indexable
from app.library.search.query_builder import LibrarySearchQuery
from app.library.storage import links_expire_at, read_links, thumb_link
from app.runs.service import RunService
from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

T = TypeVar("T")
RRF_K = 60
SIMILAR_MAX = 12
TAG_MAX_CHARS = 40
_PRIMARY_STATUSES = ("ready", "needs_review", "duplicate")
MIME_EXT = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/heic": "heic",
    "image/heif": "heif",
}
_HEIF_FAMILY = {"image/heic", "image/heif"}
_HEIC_BRANDS = {b"heic", b"heix", b"hevc", b"hevx", b"heim", b"heis"}
_HEIF_BRANDS = {b"mif1", b"msf1", b"heif"}
# EXIF tags that identify the camera or its owner (GPS IFD is dropped entirely).
_EXIF_SERIAL_TAGS = (0xA430, 0xA431, 0xA435)  # CameraOwnerName, BodySerialNumber, LensSerialNumber
_IFD0_SERIAL_TAGS = (0xC62F,)  # CameraSerialNumber


def _traced(name: str) -> Callable[[Callable[..., Awaitable[T]]], Callable[..., Awaitable[T]]]:
    def wrap(fn: Callable[..., Awaitable[T]]) -> Callable[..., Awaitable[T]]:
        @functools.wraps(fn)
        async def inner(self: LibraryService, ctx: TenantContext, *args: Any, **kwargs: Any) -> T:
            with span(f"jagarupa.library.{name}", tenant=ctx.tenant_id, demo=ctx.demo):
                return await fn(self, ctx, *args, **kwargs)

        return inner

    return wrap


# Byte helpers -------------------------------------------------------------------------------


def sniff_mime(data: bytes) -> str | None:
    """Content type from magic bytes (JPEG, PNG, WebP, HEIC/HEIF)."""
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[4:8] == b"ftyp":
        brand = data[8:12]
        if brand in _HEIC_BRANDS:
            return "image/heic"
        if brand in _HEIF_BRANDS:
            return "image/heif"
    return None


def same_type(declared: str, sniffed: str | None) -> bool:
    if sniffed is None:
        return False
    if declared in _HEIF_FAMILY and sniffed in _HEIF_FAMILY:
        return True
    return declared == sniffed


def strip_private_exif(data: bytes) -> bytes:
    """Remove GPS and camera serial / owner EXIF from a JPEG; pixels are untouched."""
    import piexif

    try:
        exif = piexif.load(data)
    except Exception:  # noqa: BLE001 - malformed EXIF: drop it entirely below
        exif = None
    if exif is not None:
        changed = False
        if exif.get("GPS"):
            exif["GPS"] = {}
            changed = True
        for tag in _EXIF_SERIAL_TAGS:
            if exif.get("Exif", {}).pop(tag, None) is not None:
                changed = True
        for tag in _IFD0_SERIAL_TAGS:
            if exif.get("0th", {}).pop(tag, None) is not None:
                changed = True
        if exif.get("0th", {}).pop(piexif.ImageIFD.GPSTag, None) is not None:
            changed = True
        if not changed:
            return data
        try:
            out = io.BytesIO()
            piexif.insert(piexif.dump(exif), data, out)
            return out.getvalue()
        except Exception:  # noqa: BLE001 - fall back to removing all EXIF
            logger.info("EXIF rewrite failed; removing EXIF")
    out = io.BytesIO()
    try:
        piexif.remove(data, out)
    except Exception:  # noqa: BLE001 - no EXIF segment at all
        return data
    return out.getvalue()


def _norm_etag(value: str | None) -> str:
    value = (value or "").strip()
    if value.startswith("W/"):
        value = value[2:]
    return value.strip('"')


def _rank(asset: LibraryAsset) -> tuple[int, str]:
    """Best member first: highest quality score, then earliest created."""
    return (-(asset.quality.score if asset.quality else 0), asset.createdAt)


def rrf(*ranked: Iterable[SearchHit], k: int = RRF_K) -> list[str]:
    scores: dict[str, float] = {}
    for hits in ranked:
        for position, hit in enumerate(hits):
            scores[hit.asset_id] = scores.get(hit.asset_id, 0.0) + 1.0 / (k + position + 1)
    return [asset_id for asset_id, _ in sorted(scores.items(), key=lambda kv: -kv[1])]


class LibraryService:
    def __init__(self, deps: LibraryDeps, runs: RunService | None) -> None:
        self.deps = deps
        self.runs = runs

    @property
    def repo(self):
        return self.deps.repo

    @property
    def blobs(self):
        return self.deps.blobs

    @property
    def search(self):
        return self.deps.search

    @property
    def config(self):
        return self.deps.config

    # Shared helpers ------------------------------------------------------------------------

    async def _asset(
        self, ctx: TenantContext, asset_id: str, *, allow_deleted: bool = False
    ) -> tuple[LibraryAsset, str]:
        found = await self.repo.get_asset(ctx, asset_id)
        if found is None or found[0].tenantId != ctx.tenant_id:
            raise JrError("NOT_FOUND")
        if found[0].status == "deleted" and not allow_deleted:
            raise JrError("NOT_FOUND")
        return found

    async def _cluster(self, ctx: TenantContext, sku_id: str) -> tuple[SkuClusterDoc, str]:
        found = await self.repo.get_cluster(ctx, sku_id)
        if found is None or found[0].tenantId != ctx.tenant_id or found[0].mergedInto:
            raise JrError("NOT_FOUND")
        return found

    @staticmethod
    def _check_etag(current: str, if_match: str | None) -> None:
        if not if_match or _norm_etag(if_match) != _norm_etag(current):
            raise JrError("LIBRARY_CONFLICT")

    async def _save(self, ctx: TenantContext, asset: LibraryAsset, etag: str | None) -> str:
        asset.updatedAt = iso()
        try:
            return await self.repo.replace_asset(ctx, asset, etag)
        except PreconditionFailed as exc:
            raise JrError("LIBRARY_CONFLICT") from exc

    async def _image_vector(self, ctx: TenantContext, asset: LibraryAsset) -> list[float] | None:
        """Vector to send with a merge-upload; None when the index already has one."""
        try:
            if await self.search.get_image_vector(ctx, asset.id) is not None:
                return None
            if asset.files.working is None:
                return None
            data = await self.blobs.get(ctx, asset.files.working)
            vector = await self.deps.ai.image_embedder.embed_image(data)
        except Exception:  # noqa: BLE001 - retried by the reconciler
            logger.warning("image vector unavailable for %s; scheduled for retry", asset.id)
            asset.embeddings.image = "pending"
            return None
        asset.embeddings.image = "ok"
        asset.embeddings.imageModel = getattr(self.deps.ai.image_embedder, "model_version", None)
        return vector

    async def _sync_index(
        self,
        ctx: TenantContext,
        asset: LibraryAsset,
        etag: str,
        *,
        text: bool = False,
        image: bool = False,
    ) -> str:
        """Push the record to the index and persist the resulting `indexState` (`stale` on
        failure, for the reconciler). Returns the latest etag."""
        try:
            if indexable(asset):
                text_vector = None
                if text:
                    text_vector = await self.deps.ai.text_embedder.embed_text(embedding_text(asset))
                    asset.embeddings.text = "ok"
                    asset.embeddings.textModel = getattr(
                        self.deps.ai.text_embedder, "model", asset.embeddings.textModel
                    )
                image_vector = await self._image_vector(ctx, asset) if image else None
                await self.search.upsert(
                    ctx,
                    [build_document(asset, text_vector=text_vector, image_vector=image_vector)],
                )
                asset.indexState = "current"
            else:
                await self.search.delete(ctx, [asset.id])
                asset.indexState = "none"
        except Exception:  # noqa: BLE001 - the reconciler re-pushes stale entries
            logger.warning("index update failed for %s; marked stale", asset.id)
            asset.indexState = "stale"
        try:
            return await self.repo.replace_asset(ctx, asset, etag)
        except PreconditionFailed:
            return etag

    async def _write(
        self,
        ctx: TenantContext,
        asset: LibraryAsset,
        etag: str | None,
        *,
        text: bool = False,
        image: bool = False,
    ) -> str:
        """Conditional record write (marked `stale` first when the index is affected), then the
        inline index push."""
        prior = asset.indexState
        affects_index = indexable(asset) or prior != "none"
        if affects_index:
            asset.indexState = "stale"
        new_etag = await self._save(ctx, asset, etag)
        if not affects_index:
            return new_etag
        return await self._sync_index(
            ctx, asset, new_etag, text=text or prior != "current", image=image
        )

    async def _view(self, ctx: TenantContext, asset: LibraryAsset, etag: str) -> LibraryAssetView:
        links = await read_links(self.blobs, ctx, asset)
        return asset.to_view(etag=etag, links=links, can_edit=can_edit(ctx))

    async def _summaries(
        self,
        ctx: TenantContext,
        assets: list[LibraryAsset],
        scores: dict[str, float] | None = None,
    ) -> list[LibraryAssetSummary]:
        group_sizes: dict[str, int] = {}
        out = []
        for asset in assets:
            dup_count = 0
            group = asset.duplicate.groupId
            if group and asset.duplicate.isPrimary:
                if group not in group_sizes:
                    members = await self.repo.list_duplicate_group(ctx, group)
                    group_sizes[group] = max(0, len(members) - 1)
                dup_count = group_sizes[group]
            out.append(
                LibraryAssetSummary.of(
                    asset,
                    thumb=await thumb_link(self.blobs, ctx, asset),
                    duplicate_count=dup_count,
                    score=(scores or {}).get(asset.id),
                )
            )
        return out

    async def _refresh_cluster(self, ctx: TenantContext, sku_id: str | None) -> None:
        """Recompute memberCount, variants and cover from member records (membership lives on
        the assets); delete the cluster when it has no members left."""
        if not sku_id:
            return
        for _ in range(5):
            found = await self.repo.get_cluster(ctx, sku_id)
            if found is None:
                return
            cluster, etag = found
            members = [
                m for m in await self.repo.list_cluster_members(ctx, sku_id) if m.cluster_member
            ]
            if not members:
                await self.repo.delete_cluster(ctx, sku_id)
                return
            ids = {m.id for m in members}
            cluster.memberCount = len(members)
            cluster.variants = sorted({m.variant for m in members if m.variant})
            if cluster.coverAssetId not in ids:
                cluster.coverAssetId = sorted(members, key=_rank)[0].id
                if "coverAssetId" in cluster.userEdited:
                    cluster.userEdited.remove("coverAssetId")
            cluster.updatedAt = iso()
            try:
                await self.repo.replace_cluster(ctx, cluster, etag)
                return
            except PreconditionFailed:
                continue
        logger.warning("could not refresh cluster %s", sku_id)

    async def _cluster_view(
        self, ctx: TenantContext, cluster: SkuClusterDoc, etag: str, cover: LibraryAsset | None
    ) -> SkuCluster:
        thumb = await thumb_link(self.blobs, ctx, cover) if cover else None
        return SkuCluster(
            id=cluster.id,
            etag=etag,
            name=cluster.name,
            variants=cluster.variants,
            coverAssetId=cluster.coverAssetId,
            coverThumb=thumb,
            memberCount=cluster.memberCount,
            source=cluster.source,
        )

    async def _cluster_result(self, ctx: TenantContext, sku_id: str) -> SkuCluster:
        cluster, etag = await self._cluster(ctx, sku_id)
        cover = None
        if cluster.coverAssetId:
            found = await self.repo.get_asset(ctx, cluster.coverAssetId)
            cover = found[0] if found else None
        return await self._cluster_view(ctx, cluster, etag, cover)

    # Upload batches (US1) ------------------------------------------------------------------

    @staticmethod
    def _batch_open(batch: LibraryBatch) -> None:
        if batch.state != "open":
            raise JrError("LIBRARY_BATCH_STATE", details={"state": batch.state})
        if batch.expiresAt <= iso():
            raise JrError("LIBRARY_BATCH_STATE", details={"state": "expired"})

    @_traced("create_batch")
    async def create_batch(
        self, ctx: TenantContext, req: CreateBatchRequest, *, source: str = "upload"
    ) -> BatchView:
        require_write(ctx)
        check_batch(self.config, req.files)
        if req.retakeOf is not None:
            if len(req.files) != 1:
                raise JrError(
                    "LIBRARY_INVALID_OPERATION", details={"reason": "retake_needs_one_file"}
                )
            await self._asset(ctx, req.retakeOf)
            source = "retake"

        batch_id = f"lb-{ulid()}"
        now = iso()
        results: list[BatchItemResult] = []
        items: list[BatchItem] = []
        first_in_batch: dict[str, str] = {}
        for file in req.files:
            existing = await self.repo.find_by_sha256(ctx, file.sha256)
            if existing is not None:
                results.append(
                    BatchItemResult(
                        clientId=file.clientId, action="exists", existingAssetId=existing.id
                    )
                )
                continue
            if file.sha256 in first_in_batch:
                results.append(
                    BatchItemResult(
                        clientId=file.clientId,
                        action="exists",
                        existingAssetId=first_in_batch[file.sha256],
                    )
                )
                continue
            asset_id = f"la-{ulid()}"
            first_in_batch[file.sha256] = asset_id
            items.append(
                BatchItem(
                    assetId=asset_id,
                    clientId=file.clientId,
                    fileName=file.fileName,
                    declaredSha256=file.sha256,
                    declaredBytes=file.bytes,
                    mime=normalize_mime(file.mime),  # type: ignore[arg-type]
                    slot=file.slot,
                )
            )
            results.append(
                BatchItemResult(clientId=file.clientId, action="upload", assetId=asset_id)
            )

        check_caps(
            self.config,
            new=len(items),
            active=await self.repo.count_active(ctx),
            ingested30=await self.repo.count_created_since(ctx, window_start()),
        )

        expires = iso(utcnow() + timedelta(minutes=self.config.batch.expiryMinutes))
        batch = LibraryBatch(
            id=batch_id,
            tenantId=ctx.tenant_id,
            createdBy=ctx.user_id,
            retakeOf=req.retakeOf,
            items=items,
            expiresAt=expires,
            createdAt=now,
        )
        await self.repo.create_batch(ctx, batch)
        for item in items:
            asset = LibraryAsset(
                id=item.assetId,
                tenantId=ctx.tenant_id,
                status="uploaded",
                slot=item.slot,
                category="logo" if item.slot == "logo" else "other",
                fingerprint=Fingerprint(sha256=item.declaredSha256),
                lineage=Lineage(
                    batchId=batch_id,
                    uploadedBy=ctx.user_id,
                    source=source,  # type: ignore[arg-type]
                    retakeOf=req.retakeOf,
                    fileName=item.fileName,
                    uploadedAt=now,
                ),
                createdAt=now,
                updatedAt=now,
            )
            await self.repo.create_asset(ctx, asset)
        return BatchView(batchId=batch_id, expiresAt=expires, items=results)

    async def prepare_put(self, ctx: TenantContext, batch_id: str, asset_id: str) -> BatchItem:
        """Checks done before the route reads any request bytes."""
        require_write(ctx)
        found = await self.repo.get_batch(ctx, batch_id)
        if found is None or found[0].tenantId != ctx.tenant_id:
            raise JrError("NOT_FOUND")
        batch = found[0]
        item = next((i for i in batch.items if i.assetId == asset_id), None)
        if item is None:
            raise JrError("NOT_FOUND")
        self._batch_open(batch)
        return item

    @_traced("put_file")
    async def put_file(
        self, ctx: TenantContext, batch_id: str, asset_id: str, body: bytes, content_type: str
    ) -> None:
        item = await self.prepare_put(ctx, batch_id, asset_id)
        mime = normalize_mime(content_type)
        check_file(self.config, item.fileName, mime, len(body))
        if not same_type(mime, sniff_mime(body)):
            raise JrError("LIBRARY_UNSUPPORTED_TYPE", details={"fileName": item.fileName})
        if hashlib.sha256(body).hexdigest() != item.declaredSha256:
            raise JrError("LIBRARY_HASH_MISMATCH", details={"assetId": asset_id})
        data = strip_private_exif(body) if mime == "image/jpeg" else body
        ref = await self.blobs.put(
            ctx, "originals", f"library/{asset_id}/original.{MIME_EXT[mime]}", data, mime
        )

        for _ in range(5):
            asset, etag = await self._asset(ctx, asset_id)
            asset.files.original = ref
            asset.updatedAt = iso()
            try:
                await self.repo.replace_asset(ctx, asset, etag)
                break
            except PreconditionFailed:
                continue
        for _ in range(5):
            found = await self.repo.get_batch(ctx, batch_id)
            if found is None:
                raise JrError("NOT_FOUND")
            batch, betag = found
            for entry in batch.items:
                if entry.assetId == asset_id:
                    entry.received = True
            try:
                await self.repo.replace_batch(ctx, batch, betag)
                return
            except PreconditionFailed:
                continue

    async def _start_ingest(
        self,
        ctx: TenantContext,
        run_id: str,
        batch_id: str,
        asset_ids: list[str],
        reason: str,
    ) -> None:
        if self.runs is None:
            raise JrError("INTERNAL_ERROR", "Run service is not available.")
        await self.runs.start(
            ctx,
            "library_ingest",
            LibraryIngestInput(batchId=batch_id, assetIds=asset_ids, reason=reason),  # type: ignore[arg-type]
            permission=LIBRARY_WRITE,
            run_id=run_id,
        )

    async def _link_run(self, ctx: TenantContext, asset_ids: list[str], run_id: str, add: bool):
        for asset_id in asset_ids:
            for _ in range(5):
                found = await self.repo.get_asset(ctx, asset_id)
                if found is None:
                    break
                asset, etag = found
                runs = [r for r in asset.lineage.runIds if r != run_id]
                if add:
                    runs.append(run_id)
                asset.lineage.runIds = runs[-20:]
                asset.updatedAt = iso()
                try:
                    await self.repo.replace_asset(ctx, asset, etag)
                    break
                except PreconditionFailed:
                    continue

    @_traced("commit_batch")
    async def commit_batch(self, ctx: TenantContext, batch_id: str) -> IngestAccepted:
        require_write(ctx)
        found = await self.repo.get_batch(ctx, batch_id)
        if found is None or found[0].tenantId != ctx.tenant_id:
            raise JrError("NOT_FOUND")
        batch, betag = found
        self._batch_open(batch)

        records = {
            a.id: a for a, _ in await self.repo.get_assets(ctx, [i.assetId for i in batch.items])
        }
        received = [
            i.assetId
            for i in batch.items
            if i.assetId in records and records[i.assetId].files.original is not None
        ]
        missing = [i.assetId for i in batch.items if i.assetId not in received]
        if not received:
            raise JrError("LIBRARY_INVALID_OPERATION", details={"reason": "nothing_to_ingest"})

        run_id = f"r-{ulid()}"
        batch.state = "committed"
        batch.runId = run_id
        try:
            await self.repo.replace_batch(ctx, batch, betag)
        except PreconditionFailed as exc:
            current = await self.repo.get_batch(ctx, batch_id)
            state = current[0].state if current else "expired"
            raise JrError("LIBRARY_BATCH_STATE", details={"state": state}) from exc

        now = iso()
        for asset_id in missing:
            found_asset = await self.repo.get_asset(ctx, asset_id)
            if found_asset is None:
                continue
            asset, etag = found_asset
            if asset.status == "deleted":
                continue
            asset.status = "failed"
            asset.failure = Failure(code="upload_incomplete", step="upload", at=now)
            asset.lineage.runIds = [*asset.lineage.runIds, run_id][-20:]
            try:
                await self._save(ctx, asset, etag)
            except JrError:
                logger.warning("could not mark %s upload_incomplete", asset_id)
        await self._link_run(ctx, received, run_id, add=True)

        sources = {records[i].lineage.source for i in received}
        reason = "seed" if sources == {"seed"} else "upload"
        try:
            await self._start_ingest(ctx, run_id, batch_id, received, reason)
        except BaseException:
            await self._link_run(ctx, received, run_id, add=False)
            reopened = await self.repo.get_batch(ctx, batch_id)
            if reopened is not None:
                batch, betag = reopened
                batch.state = "open"
                batch.runId = None
                try:
                    await self.repo.replace_batch(ctx, batch, betag)
                except PreconditionFailed:
                    pass
            raise
        return IngestAccepted(runId=run_id, batchId=batch_id, assetIds=received)

    @_traced("reingest")
    async def reingest(self, ctx: TenantContext, asset_id: str) -> IngestAccepted:
        require_write(ctx)
        asset, _ = await self._asset(ctx, asset_id, allow_deleted=True)
        allowed = asset.status in ("failed", "ready", "needs_review") or (
            is_stuck_candidate(asset) and await latest_run_finished(self.runs, ctx, asset)
        )
        if not allowed or asset.safety.status == "quarantined" or asset.files.original is None:
            raise JrError("LIBRARY_ASSET_UNAVAILABLE", details={"status": asset.status})
        run_id = f"r-{ulid()}"
        await self._link_run(ctx, [asset_id], run_id, add=True)
        try:
            await self._start_ingest(ctx, run_id, asset.lineage.batchId, [asset_id], "reingest")
        except BaseException:
            await self._link_run(ctx, [asset_id], run_id, add=False)
            raise
        return IngestAccepted(runId=run_id, batchId=asset.lineage.batchId, assetIds=[asset_id])

    # List, search and detail (US6) ---------------------------------------------------------

    @_traced("list_assets")
    async def list_assets(
        self,
        ctx: TenantContext,
        *,
        q: str | None = None,
        flt: AssetFilter | None = None,
        group_by: str = "none",
        cursor: str | None = None,
        limit: int = 30,
    ) -> AssetPage:
        require_read(ctx)
        flt = flt or AssetFilter()
        limit = max(1, min(limit, 60))
        field = {"category": "category", "sku": "skuClusterId"}.get(group_by)
        text = (q or "").strip()
        if text:
            return await self._search_page(ctx, text, flt, field, cursor, limit)

        rows, next_cursor = await self.repo.list_assets(ctx, flt, cursor, limit)
        items = await self._summaries(ctx, [a for a, _ in rows])
        groups = None
        if field:
            counts = await self.repo.group_counts(ctx, flt, field)
            groups = await self._groups(ctx, field, counts)
        return AssetPage(
            items=items, groups=groups, nextCursor=next_cursor, linksExpireAt=links_expire_at()
        )

    async def _search_page(
        self,
        ctx: TenantContext,
        text: str,
        flt: AssetFilter,
        field: str | None,
        cursor: str | None,
        limit: int,
    ) -> AssetPage:
        skip = 0
        if cursor:
            try:
                skip = int(cursor.removeprefix("o:"))
            except ValueError as exc:
                raise JrError(
                    "VALIDATION_ERROR", details={"fields": {"cursor": "invalid"}}
                ) from exc
        try:
            query = LibrarySearchQuery.user_search(
                ctx, text, flt=flt, top=limit, skip=skip, facets=(field,) if field else ()
            )
        except ValueError as exc:
            raise JrError("VALIDATION_ERROR", details={"fields": {"filter": str(exc)}}) from exc
        page = await self.search.query(ctx, query)
        order = [h.asset_id for h in page.hits]
        scores = {h.asset_id: h.score for h in page.hits}
        records = {a.id: a for a, _ in await self.repo.get_assets(ctx, order)}
        assets = [
            records[i]
            for i in order
            if i in records
            and records[i].status != "deleted"
            and records[i].tenantId == ctx.tenant_id
        ]
        groups = None
        if field:
            groups = await self._groups(ctx, field, page.facets.get(field, {}))
        return AssetPage(
            items=await self._summaries(ctx, assets, scores),
            groups=groups,
            nextCursor=f"o:{skip + limit}" if len(page.hits) >= limit else None,
            linksExpireAt=links_expire_at(),
        )

    async def _groups(
        self, ctx: TenantContext, field: str, counts: dict[str, int]
    ) -> list[AssetGroup]:
        if field == "category":
            order = {c: i for i, c in enumerate(self.config.categories)}
            return [
                AssetGroup(key=k, label=k, count=n)
                for k, n in sorted(counts.items(), key=lambda kv: order.get(kv[0], 99))
                if n > 0
            ]
        names = {c.id: c.name for c, _ in await self.repo.list_clusters(ctx)}
        groups = [
            AssetGroup(key=k, label=names[k], count=n)
            for k, n in counts.items()
            if k in names and n
        ]
        return sorted(groups, key=lambda g: g.label.lower())

    @_traced("get_asset")
    async def get_asset(self, ctx: TenantContext, asset_id: str) -> LibraryAssetView:
        require_read(ctx)
        asset, etag = await self._asset(ctx, asset_id)
        return await self._view(ctx, asset, etag)

    # Edits (US6, US3) ----------------------------------------------------------------------

    @_traced("update_asset")
    async def update_asset(
        self, ctx: TenantContext, asset_id: str, req: UpdateAssetRequest, if_match: str | None
    ) -> LibraryAssetView:
        require_write(ctx)
        asset, etag = await self._asset(ctx, asset_id)
        self._check_etag(etag, if_match)
        fields = set(req.model_fields_set)
        if not fields:
            raise JrError("VALIDATION_ERROR", details={"fields": {"body": "no fields"}})
        text_changed = False
        old_category = asset.category
        old_cluster = asset.skuClusterId

        if "category" in fields:
            if req.category is None:
                raise JrError("VALIDATION_ERROR", details={"fields": {"category": "required"}})
            text_changed |= req.category != asset.category
            asset.category = req.category
            if asset.category in self.config.consentCategories:
                if asset.people.consent == "not_applicable":
                    asset.people.consent = "unknown"
            elif asset.people.count == 0 and asset.people.consent == "unknown":
                asset.people.consent = "not_applicable"
            if not self.config.is_product(asset.category):
                asset.skuClusterId = None
        if "productName" in fields:
            text_changed |= req.productName != asset.productName
            asset.productName = req.productName
        if "variant" in fields:
            text_changed |= req.variant != asset.variant
            asset.variant = req.variant
        if "tags" in fields:
            tags = [t.strip() for t in (req.tags or []) if t and t.strip()]
            if any(len(t) > TAG_MAX_CHARS for t in tags):
                raise JrError("VALIDATION_ERROR", details={"fields": {"tags": "too long"}})
            tags = list(dict.fromkeys(tags))
            desc = asset.description or Description()
            text_changed |= tags != desc.tags
            desc.tags = tags
            asset.description = desc
        if "skuClusterId" in fields:
            target = req.skuClusterId
            if target is not None:
                if not self.config.is_product(asset.category):
                    raise JrError("LIBRARY_INVALID_OPERATION", details={"reason": "not_product"})
                await self._cluster(ctx, target)
            asset.skuClusterId = target
        for name in ("category", "productName", "variant", "tags", "skuClusterId"):
            if name in fields and name not in asset.userEdited:
                asset.userEdited.append(name)  # type: ignore[arg-type]

        await self._write(ctx, asset, etag, text=text_changed)
        for sku in {old_cluster, asset.skuClusterId} - {None}:
            await self._refresh_cluster(ctx, sku)

        became_product = self.config.is_product(asset.category) and not self.config.is_product(
            old_category
        )
        if became_product and asset.status in ("ready", "needs_review"):
            try:
                await self.reingest(ctx, asset_id)
            except JrError as exc:
                logger.warning(
                    "recategorization reingest not started for %s: %s", asset_id, exc.code
                )
        asset, etag = await self._asset(ctx, asset_id)
        return await self._view(ctx, asset, etag)

    @_traced("delete_asset")
    async def delete_asset(self, ctx: TenantContext, asset_id: str, if_match: str | None) -> None:
        require_write(ctx)
        if ctx.demo:
            raise JrError("DEMO_READ_ONLY")
        asset, etag = await self._asset(ctx, asset_id)
        self._check_etag(etag, if_match)
        now = iso()
        tomb = LibraryAsset(
            id=asset.id,
            tenantId=asset.tenantId,
            status="deleted",
            slot=asset.slot,
            category=asset.category,
            fingerprint=Fingerprint(sha256=asset.fingerprint.sha256),
            lineage=Lineage(
                batchId=asset.lineage.batchId,
                uploadedBy="",
                fileName="",
                uploadedAt=asset.createdAt,
            ),
            purgeState="pending",
            indexState="none",
            createdAt=asset.createdAt,
            updatedAt=now,
            deletedAt=now,
            deletedBy=ctx.user_id,
        )
        tomb_etag = await self._save(ctx, tomb, etag)
        await self.deps.audit.record(
            ctx,
            "library.asset_deleted",
            target=asset.id,
            before={"status": asset.status, "category": asset.category},
        )
        try:
            await self.blobs.delete_asset_files(ctx, asset.id)
            await self.search.delete(ctx, [asset.id])
            tomb.purgeState = "done"
            await self.repo.replace_asset(ctx, tomb, tomb_etag)
        except Exception:  # noqa: BLE001 - the reconciler finishes pending purges
            logger.warning("purge of %s deferred to the reconciler", asset.id)

        if asset.duplicate.isPrimary and asset.duplicate.groupId:
            await self.promote_next(
                ctx, asset.duplicate.groupId, exclude=asset.id, carry_sku=asset.skuClusterId
            )
        await self._refresh_cluster(ctx, asset.skuClusterId)

    async def promote_next(
        self, ctx: TenantContext, group_id: str, *, exclude: str, carry_sku: str | None
    ) -> None:
        """The primary `exclude` left the group (deleted, quarantined): the best remaining
        member becomes primary and inherits the old primary's product."""
        members = [
            m for m in await self.repo.list_duplicate_group(ctx, group_id) if m.id != exclude
        ]
        candidates = [
            m for m in members if m.status in _PRIMARY_STATUSES and m.safety.status != "quarantined"
        ]
        if not candidates:
            return
        best = sorted(candidates, key=_rank)[0]
        await self._set_primary(ctx, best, members, carry_sku=carry_sku)

    async def _set_primary(
        self,
        ctx: TenantContext,
        new_primary: LibraryAsset,
        members: list[LibraryAsset],
        *,
        carry_sku: str | None = None,
    ) -> None:
        """Make `new_primary` the group's primary. Status only moves between ready /
        needs_review / duplicate; other states (failed, quarantined, ...) are kept."""
        touched: set[str | None] = {carry_sku}
        for member in members:
            if member.id == new_primary.id:
                continue
            found = await self.repo.get_asset(ctx, member.id)
            if found is None or found[0].status == "deleted":
                continue
            record, etag = found
            was_primary = record.duplicate.isPrimary
            if was_primary and carry_sku is None:
                carry_sku = record.skuClusterId
                touched.add(carry_sku)
            record.duplicate.isPrimary = False
            record.duplicate.primaryId = new_primary.id
            if was_primary and record.status in ("ready", "needs_review"):
                record.status = "duplicate"
            if was_primary:
                await self._write(ctx, record, etag)
                touched.add(record.skuClusterId)
            else:
                await self._save(ctx, record, etag)
        found = await self.repo.get_asset(ctx, new_primary.id)
        if found is None:
            return
        record, etag = found
        record.duplicate.isPrimary = True
        record.duplicate.primaryId = None
        if record.status in _PRIMARY_STATUSES:
            record.status = "needs_review" if record.safety.status == "needs_review" else "ready"
        touched.add(record.skuClusterId)
        if (
            carry_sku
            and "skuClusterId" not in record.userEdited
            and self.config.is_product(record.category)
            and await self.repo.get_cluster(ctx, carry_sku) is not None
        ):
            record.skuClusterId = carry_sku
        await self._write(ctx, record, etag, text=True, image=True)
        for sku_id in sorted(t for t in touched | {record.skuClusterId} if t):
            await self._refresh_cluster(ctx, sku_id)

    @_traced("set_consent")
    async def set_consent(
        self, ctx: TenantContext, asset_id: str, req: ConsentRequest, if_match: str | None
    ) -> LibraryAssetView:
        require_write(ctx)
        asset, etag = await self._asset(ctx, asset_id)
        self._check_etag(etag, if_match)
        before = asset.people.consent
        asset.people.consent = req.consent
        asset.people.consentBy = ctx.user_id
        asset.people.consentAt = iso()
        etag = await self._write(ctx, asset, etag)
        await self.deps.audit.record(
            ctx,
            "library.consent_changed",
            target=asset.id,
            before={"consent": before},
            after={"consent": req.consent, "attestation": req.attestation},
        )
        return await self._view(ctx, asset, etag)

    @_traced("confirm_safety")
    async def confirm_safety(
        self, ctx: TenantContext, asset_id: str, if_match: str | None
    ) -> LibraryAssetView:
        require_write(ctx)
        asset, etag = await self._asset(ctx, asset_id)
        self._check_etag(etag, if_match)
        if asset.status != "needs_review" or asset.safety.status != "needs_review":
            raise JrError("LIBRARY_ASSET_UNAVAILABLE", details={"status": asset.status})
        asset.safety.status = "pass"
        asset.safety.confirmedBy = ctx.user_id
        asset.status = "ready"
        etag = await self._write(ctx, asset, etag)
        await self.deps.audit.record(
            ctx,
            "library.safety_confirmed",
            target=asset.id,
            before={"safety": "needs_review"},
            after={"safety": "pass"},
        )
        return await self._view(ctx, asset, etag)

    @_traced("override_duplicate")
    async def override_duplicate(
        self, ctx: TenantContext, asset_id: str, req: DuplicateOverrideRequest
    ) -> DuplicateGroup:
        require_write(ctx)
        asset, etag = await self._asset(ctx, asset_id)
        if asset.status not in _PRIMARY_STATUSES or asset.safety.status == "quarantined":
            raise JrError("LIBRARY_ASSET_UNAVAILABLE", details={"status": asset.status})
        group_id = asset.duplicate.groupId
        if asset.duplicate.isPrimary or not group_id:
            raise JrError("LIBRARY_INVALID_OPERATION", details={"reason": "not_duplicate"})
        members = await self.repo.list_duplicate_group(ctx, group_id)
        primary_id = asset.duplicate.primaryId or next(
            (m.id for m in members if m.duplicate.isPrimary and m.id != asset.id), None
        )

        if req.action == "not_duplicate":
            not_dup = list(
                dict.fromkeys([*asset.duplicate.notDuplicateOf, *(p for p in [primary_id] if p)])
            )
            asset.duplicate = Duplicate(
                groupId=None, isPrimary=True, primaryId=None, notDuplicateOf=not_dup[-50:]
            )
            asset.status = "needs_review" if asset.safety.status == "needs_review" else "ready"
            await self._write(ctx, asset, etag, text=True, image=True)
            if primary_id:
                for _ in range(5):
                    found = await self.repo.get_asset(ctx, primary_id)
                    if found is None:
                        break
                    primary, petag = found
                    if asset.id not in primary.duplicate.notDuplicateOf:
                        primary.duplicate.notDuplicateOf = [
                            *primary.duplicate.notDuplicateOf,
                            asset.id,
                        ][-50:]
                    try:
                        await self._save(ctx, primary, petag)
                        break
                    except JrError:
                        continue
            await self._refresh_cluster(ctx, asset.skuClusterId)
            result = DuplicateGroup(groupId=None, primaryId=asset.id, memberIds=[asset.id])
        else:
            await self._set_primary(ctx, asset, members)
            result = DuplicateGroup(
                groupId=group_id, primaryId=asset.id, memberIds=[m.id for m in members]
            )
        await self.deps.audit.record(
            ctx,
            "library.duplicate_overridden",
            target=asset.id,
            before={"primaryId": primary_id},
            after={"action": req.action, "primaryId": result.primaryId},
        )
        return result

    # Products (US3) ------------------------------------------------------------------------

    @_traced("list_skus")
    async def list_skus(self, ctx: TenantContext) -> SkuList:
        require_read(ctx)
        clusters = [(c, e) for c, e in await self.repo.list_clusters(ctx) if not c.mergedInto]
        cover_ids = [c.coverAssetId for c, _ in clusters if c.coverAssetId]
        covers = {a.id: a for a, _ in await self.repo.get_assets(ctx, cover_ids)}
        items = [
            await self._cluster_view(ctx, c, e, covers.get(c.coverAssetId or ""))
            for c, e in clusters
        ]
        return SkuList(items=items)

    async def _move_members(
        self, ctx: TenantContext, assets: list[LibraryAsset], target: str
    ) -> None:
        for member in assets:
            for _ in range(5):
                found = await self.repo.get_asset(ctx, member.id)
                if found is None:
                    break
                record, etag = found
                record.skuClusterId = target
                if "skuClusterId" not in record.userEdited:
                    record.userEdited.append("skuClusterId")
                try:
                    await self._write(ctx, record, etag)
                    break
                except JrError:
                    continue

    @_traced("merge_skus")
    async def merge_skus(self, ctx: TenantContext, req: MergeRequest) -> SkuCluster:
        require_write(ctx)
        sources = list(dict.fromkeys(req.sourceIds))
        if req.targetId in sources:
            raise JrError("LIBRARY_INVALID_OPERATION", details={"reason": "merge_into_self"})
        target, target_etag = await self._cluster(ctx, req.targetId)
        for sku_id in sources:
            await self._cluster(ctx, sku_id)
        for sku_id in sources:
            members = await self.repo.list_cluster_members(ctx, sku_id)
            await self._move_members(ctx, members, target.id)
            await self.repo.delete_cluster(ctx, sku_id)
        for _ in range(5):
            target, target_etag = await self._cluster(ctx, req.targetId)
            target.source = "user"
            try:
                await self.repo.replace_cluster(ctx, target, target_etag)
                break
            except PreconditionFailed:
                continue
        await self._refresh_cluster(ctx, target.id)
        await self.deps.audit.record(
            ctx, "library.sku_merged", target=target.id, after={"sourceIds": sources}
        )
        return await self._cluster_result(ctx, target.id)

    @_traced("update_sku")
    async def update_sku(
        self, ctx: TenantContext, sku_id: str, req: UpdateSkuRequest, if_match: str | None
    ) -> SkuCluster:
        require_write(ctx)
        cluster, etag = await self._cluster(ctx, sku_id)
        self._check_etag(etag, if_match)
        fields = set(req.model_fields_set)
        if not fields:
            raise JrError("VALIDATION_ERROR", details={"fields": {"body": "no fields"}})
        if "name" in fields and req.name:
            cluster.name = req.name.strip() or cluster.name
            cluster.source = "user"
            if "name" not in cluster.userEdited:
                cluster.userEdited.append("name")
        if "coverAssetId" in fields and req.coverAssetId:
            found = await self.repo.get_asset(ctx, req.coverAssetId)
            if found is None or found[0].status == "deleted":
                raise JrError("NOT_FOUND")
            if found[0].skuClusterId != sku_id:
                raise JrError("LIBRARY_INVALID_OPERATION", details={"reason": "cover_not_member"})
            cluster.coverAssetId = req.coverAssetId
            if "coverAssetId" not in cluster.userEdited:
                cluster.userEdited.append("coverAssetId")
        cluster.updatedAt = iso()
        try:
            await self.repo.replace_cluster(ctx, cluster, etag)
        except PreconditionFailed as exc:
            raise JrError("LIBRARY_CONFLICT") from exc
        return await self._cluster_result(ctx, sku_id)

    @_traced("split_sku")
    async def split_sku(self, ctx: TenantContext, sku_id: str, req: SplitRequest) -> SkuCluster:
        require_write(ctx)
        cluster, _ = await self._cluster(ctx, sku_id)
        wanted = list(dict.fromkeys(req.assetIds))
        found = {a.id: a for a, _ in await self.repo.get_assets(ctx, wanted)}
        if any(i not in found or found[i].status == "deleted" for i in wanted):
            raise JrError("NOT_FOUND")
        selected = [found[i] for i in wanted]
        if any(a.skuClusterId != sku_id for a in selected):
            raise JrError("LIBRARY_INVALID_OPERATION", details={"reason": "not_member"})
        members = await self.repo.list_cluster_members(ctx, sku_id)
        if {m.id for m in members} <= set(wanted):
            raise JrError("LIBRARY_INVALID_OPERATION", details={"reason": "split_all"})

        names = Counter(a.productName for a in selected if a.productName)
        name = (req.name or "").strip() or (names.most_common(1)[0][0] if names else cluster.name)
        now = iso()
        new_cluster = SkuClusterDoc(
            id=f"sku-{ulid()}",
            tenantId=ctx.tenant_id,
            name=name[:80],
            variants=sorted({a.variant for a in selected if a.variant}),
            coverAssetId=sorted(selected, key=_rank)[0].id,
            memberCount=len(selected),
            source="user",
            userEdited=["name"] if req.name else [],
            createdAt=now,
            updatedAt=now,
        )
        await self.repo.create_cluster(ctx, new_cluster)
        await self._move_members(ctx, selected, new_cluster.id)
        await self._refresh_cluster(ctx, sku_id)
        await self._refresh_cluster(ctx, new_cluster.id)
        await self.deps.audit.record(
            ctx,
            "library.sku_split",
            target=sku_id,
            after={"newSkuId": new_cluster.id, "assetIds": wanted},
        )
        return await self._cluster_result(ctx, new_cluster.id)

    # Limits --------------------------------------------------------------------------------

    @_traced("limits")
    async def limits(self, ctx: TenantContext) -> LibraryLimits:
        require_read(ctx)
        return await usage(self.config, self.repo, ctx)

    # Similarity (US7, FR-045, FR-046) ------------------------------------------------------

    @_traced("find_similar")
    async def find_similar(
        self,
        ctx: TenantContext,
        *,
        asset_id: str | None,
        text: str | None,
        categories: list[str] | None,
        composition_eligible: bool,
        limit: int = SIMILAR_MAX,
    ) -> SimilarResult:
        """Stable internal function (composition, brand kit, MCP `find_similar_assets`).

        Tenant scope comes only from `ctx`; results are usable primaries of the tenant, and
        with `composition_eligible` also consented, safety-pass and ready (checked in the index
        filter and again on the loaded records)."""
        require_read(ctx)
        limit = max(1, min(int(limit), SIMILAR_MAX))
        cats = tuple(dict.fromkeys(categories or ()))
        if any(c not in CATEGORIES for c in cats):
            raise JrError("VALIDATION_ERROR", details={"fields": {"category": "unknown"}})

        exclude: set[str] = set()
        vector: list[float] | None = None
        if asset_id:
            asset, _ = await self._asset(ctx, asset_id, allow_deleted=True)
            if not asset.usable:
                raise JrError("LIBRARY_ASSET_UNAVAILABLE", details={"status": asset.status})
            exclude.add(asset.id)
            if asset.duplicate.groupId:
                exclude.update(
                    m.id for m in await self.repo.list_duplicate_group(ctx, asset.duplicate.groupId)
                )
            vector = await self.search.get_image_vector(ctx, asset.id)
            query_text = embedding_text(asset)
        elif text and text.strip():
            query_text = text.strip()[:200]
        else:
            raise JrError("VALIDATION_ERROR", details={"fields": {"assetId": "or text required"}})

        k = limit * 2 + len(exclude)
        common = {
            "categories": cats,
            "exclude_ids": sorted(exclude),
            "eligible": composition_eligible,
            "top": k,
        }
        image_hits: list[SearchHit] = []
        if vector is not None:
            image_q = LibrarySearchQuery.similar(ctx, image_vector=vector, **common)
            image_hits = (await self.search.query(ctx, image_q)).hits
        text_hits: list[SearchHit] = []
        if query_text:
            text_q = LibrarySearchQuery.similar(ctx, text=query_text, **common)
            text_hits = (await self.search.query(ctx, text_q)).hits

        order = rrf(image_hits, text_hits)
        scores = {h.asset_id: h.score for h in text_hits}
        scores.update({h.asset_id: h.score for h in image_hits})
        records = {a.id: a for a, _ in await self.repo.get_assets(ctx, order)}
        chosen: list[LibraryAsset] = []
        for candidate_id in order:
            record = records.get(candidate_id)
            if record is None or record.id in exclude or record.tenantId != ctx.tenant_id:
                continue
            if not record.usable or (cats and record.category not in cats):
                continue
            if composition_eligible and not record.composition_eligible:
                continue
            chosen.append(record)
            if len(chosen) >= limit:
                break
        return SimilarResult(
            mode="hybrid" if vector is not None else "text_only",
            items=await self._summaries(ctx, chosen, scores),
        )
