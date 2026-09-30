"""Library reconciler (research R11): an in-process loop in the single api replica.

Every `reconcile.intervalSeconds`, per tenant that owns library documents (system context):
re-push `indexState: stale` entries, finish `purgeState: pending` deletes, expire open batches
past `expiresAt` (their never-committed records and blobs are removed), delete committed or
expired batches after `keepCommittedDays`, purge quarantined originals after
`quarantinePurgeDays`, retry pending image vectors, and fail `uploaded` / `processing` assets
whose latest ingest run already ended (`ingest_interrupted`).
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from app.core.ids import iso, utcnow
from app.core.telemetry import span
from app.db.errors import PreconditionFailed
from app.library.lifecycle import fail_interrupted, is_stuck_candidate, latest_run_finished
from app.library.models import LibraryAsset
from app.library.search.documents import build_document, embedding_text, indexable
from app.tenancy.context import TenantContext

if TYPE_CHECKING:
    from app.library.ports import LibraryDeps
    from app.runs.service import RunService
    from app.tenancy.repository import TenantRepository

logger = logging.getLogger(__name__)


def _parse(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


class LibraryReconciler:
    def __init__(
        self, deps: LibraryDeps, tenants: TenantRepository, runs: RunService | None = None
    ) -> None:
        self.deps = deps
        self.tenants = tenants
        self.runs = runs
        self._task: asyncio.Task[None] | None = None
        # Additional per-tenant repairs registered by later features (011: campaign entries).
        self.after_tenant: list[Any] = []

    # One pass ------------------------------------------------------------------------------

    async def run_once(self, tenant_ids: list[str] | None = None) -> dict[str, int]:
        stats = {
            "reindexed": 0,
            "purged": 0,
            "expired": 0,
            "batches": 0,
            "vectors": 0,
            "interrupted": 0,
        }
        ids = (
            tenant_ids
            if tenant_ids is not None
            else await self.deps.repo.system_tenants_with_library()
        )
        for tenant_id in ids:
            tenant = await self.tenants.system_get_tenant(tenant_id)
            if tenant is None:
                continue
            ctx = TenantContext.system_for(tenant)
            with span("jagarupa.library.reconcile", tenant=tenant_id):
                try:
                    await self._tenant(ctx, stats)
                    for repair in self.after_tenant:
                        await repair(ctx)
                except Exception:  # noqa: BLE001 - one tenant never blocks the others
                    logger.exception("library reconcile failed for %s", tenant_id)
        return stats

    async def reindex_tenant(self, ctx: TenantContext) -> int:
        """Rebuild every index entry of the tenant from the records (reindex script)."""
        count = 0
        rows, cursor = [], None
        from app.library.ports import AssetFilter

        while True:
            page, cursor = await self.deps.repo.list_assets(
                ctx, AssetFilter(include_duplicates=True), cursor, 60
            )
            rows.extend(page)
            if not cursor:
                break
        for asset, etag in rows:
            asset.indexState = "stale"
            if await self._reindex(ctx, asset, etag, image=True):
                count += 1
        return count

    async def _tenant(self, ctx: TenantContext, stats: dict[str, int]) -> None:
        now = utcnow()
        cfg = self.deps.config.reconcile
        for asset in await self.deps.repo.list_for_reconcile(ctx):
            found = await self.deps.repo.get_asset(ctx, asset.id)
            if found is None:
                continue
            asset, etag = found
            try:
                if is_stuck_candidate(asset):
                    if await latest_run_finished(self.runs, ctx, asset):
                        run_id = asset.lineage.runIds[-1]
                        done = await fail_interrupted(self.deps.repo, ctx, [asset.id], run_id)
                        stats["interrupted"] += len(done)
                    continue
                if asset.purgeState == "pending":
                    if await self._purge(ctx, asset, etag):
                        stats["purged"] += 1
                    continue
                if asset.status == "quarantined" and asset.files.original is not None:
                    since = _parse(asset.processedAt or asset.createdAt)
                    if since and now - since >= timedelta(days=cfg.quarantinePurgeDays):
                        await self.deps.blobs.delete_asset_files(ctx, asset.id)
                        asset.files.original = None
                        asset.files.working = None
                        asset.files.thumb = None
                        asset.cutout.file = None
                        asset.updatedAt = iso()
                        etag = await self.deps.repo.replace_asset(ctx, asset, etag)
                        stats["purged"] += 1
                if asset.embeddings.image == "pending" and self._retry_due(asset, now):
                    if await self._retry_vector(ctx, asset, etag):
                        stats["vectors"] += 1
                    continue
                if asset.indexState == "stale":
                    if await self._reindex(ctx, asset, etag):
                        stats["reindexed"] += 1
            except PreconditionFailed:
                continue
            except Exception:  # noqa: BLE001 - retried on the next pass
                logger.warning("reconcile of %s failed", asset.id)
        await self._batches(ctx, now, stats)

    def _retry_due(self, asset: LibraryAsset, now: datetime) -> bool:
        cfg = self.deps.config.reconcile
        if asset.embeddings.imageRetries >= cfg.imageVectorMaxRetries:
            return False
        last = _parse(asset.updatedAt)
        return last is None or now - last >= timedelta(minutes=cfg.imageVectorRetryMinutes)

    async def _purge(self, ctx: TenantContext, asset: LibraryAsset, etag: str) -> bool:
        await self.deps.blobs.delete_asset_files(ctx, asset.id)
        await self.deps.search.delete(ctx, [asset.id])
        asset.purgeState = "done"
        asset.indexState = "none"
        await self.deps.repo.replace_asset(ctx, asset, etag)
        return True

    async def _reindex(
        self, ctx: TenantContext, asset: LibraryAsset, etag: str, *, image: bool = False
    ) -> bool:
        try:
            if indexable(asset):
                text_vector = await self.deps.ai.text_embedder.embed_text(embedding_text(asset))
                image_vector = None
                if image and asset.files.working is not None:
                    image_vector = await self._image_vector(ctx, asset)
                doc = build_document(asset, text_vector=text_vector, image_vector=image_vector)
                await self.deps.search.upsert(ctx, [doc])
                asset.indexState = "current"
            else:
                await self.deps.search.delete(ctx, [asset.id])
                asset.indexState = "none"
        except Exception:  # noqa: BLE001 - stays stale for the next pass
            logger.warning("re-index of %s failed", asset.id)
            return False
        await self.deps.repo.replace_asset(ctx, asset, etag)
        return True

    async def _image_vector(self, ctx: TenantContext, asset: LibraryAsset) -> list[float] | None:
        try:
            existing = await self.deps.search.get_image_vector(ctx, asset.id)
            if existing is not None:
                return existing
            assert asset.files.working is not None
            data = await self.deps.blobs.get(ctx, asset.files.working)
            vector = await self.deps.ai.image_embedder.embed_image(data)
        except Exception:  # noqa: BLE001
            return None
        asset.embeddings.image = "ok"
        asset.embeddings.imageModel = getattr(self.deps.ai.image_embedder, "model_version", None)
        return vector

    async def _retry_vector(self, ctx: TenantContext, asset: LibraryAsset, etag: str) -> bool:
        cfg = self.deps.config.reconcile
        vector = None
        if asset.files.working is not None:
            try:
                data = await self.deps.blobs.get(ctx, asset.files.working)
                vector = await self.deps.ai.image_embedder.embed_image(data)
            except Exception:  # noqa: BLE001
                vector = None
        if vector is None:
            asset.embeddings.imageRetries = min(10, asset.embeddings.imageRetries + 1)
            if asset.embeddings.imageRetries >= cfg.imageVectorMaxRetries:
                asset.embeddings.image = "failed"
            asset.updatedAt = iso()
            await self.deps.repo.replace_asset(ctx, asset, etag)
            return False
        asset.embeddings.image = "ok"
        asset.embeddings.imageModel = getattr(self.deps.ai.image_embedder, "model_version", None)
        try:
            if indexable(asset):
                text_vector = None
                if asset.indexState != "current":
                    text_vector = await self.deps.ai.text_embedder.embed_text(embedding_text(asset))
                await self.deps.search.upsert(
                    ctx,
                    [build_document(asset, text_vector=text_vector, image_vector=vector)],
                )
                asset.indexState = "current"
        except Exception:  # noqa: BLE001
            asset.indexState = "stale"
        asset.updatedAt = iso()
        await self.deps.repo.replace_asset(ctx, asset, etag)
        return True

    async def _batches(self, ctx: TenantContext, now: datetime, stats: dict[str, int]) -> None:
        keep = timedelta(days=self.deps.config.batch.keepCommittedDays)
        for batch in await self.deps.repo.list_batches(ctx):
            try:
                if batch.state == "open" and batch.expiresAt <= iso(now):
                    for item in batch.items:
                        found = await self.deps.repo.get_asset(ctx, item.assetId)
                        if found is None:
                            continue
                        asset = found[0]
                        if asset.status == "uploaded" and not asset.lineage.runIds:
                            await self.deps.blobs.delete_asset_files(ctx, asset.id)
                            await self.deps.repo.remove_asset(ctx, asset.id)
                    found_batch = await self.deps.repo.get_batch(ctx, batch.id)
                    if found_batch is not None and found_batch[0].state == "open":
                        expired, betag = found_batch
                        expired.state = "expired"
                        await self.deps.repo.replace_batch(ctx, expired, betag)
                    stats["expired"] += 1
                    continue
                created = _parse(batch.createdAt)
                if batch.state in ("committed", "expired") and created and now - created >= keep:
                    await self.deps.repo.delete_batch(ctx, batch.id)
                    stats["batches"] += 1
            except PreconditionFailed:
                continue
            except Exception:  # noqa: BLE001
                logger.warning("batch reconcile of %s failed", batch.id)

    # Background loop -----------------------------------------------------------------------

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._loop(), name="library-reconciler")

    async def _loop(self) -> None:
        interval = max(5, self.deps.config.reconcile.intervalSeconds)
        while True:
            try:
                await self.run_once()
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001
                logger.exception("library reconcile pass failed")
            await asyncio.sleep(interval)

    async def stop(self) -> None:
        task, self._task = self._task, None
        if task is None:
            return
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await task
