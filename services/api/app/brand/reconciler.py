"""Brand reconciler (T055, research R10): an in-process loop in the single api replica.

Every 5 minutes, per tenant with a brand (system context): finish a confirm whose version exists
while the brand pointer lags (`latestVersion`, `activeVersion`), clear a stale `activeKitRunId`
after its run ended, drop a `draftId` whose draft is gone and delete orphan draft folders older
than 7 days.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from datetime import timedelta
from typing import TYPE_CHECKING

from app.brand import brands
from app.brand.models import Brand
from app.brand.storage import draft_prefix
from app.core.ids import iso, utcnow
from app.core.telemetry import span
from app.tenancy.context import TenantContext

if TYPE_CHECKING:
    from app.brand.ports import BrandDeps
    from app.brand.service import BrandService
    from app.tenancy.repository import TenantRepository

logger = logging.getLogger(__name__)

INTERVAL_SECONDS = 300
ORPHAN_DRAFT_DAYS = 7
MAX_PROBE = 50


class BrandReconciler:
    def __init__(self, deps: BrandDeps, service: BrandService, tenants: TenantRepository) -> None:
        self.deps = deps
        self.service = service
        self.tenants = tenants
        self._task: asyncio.Task[None] | None = None

    async def run_once(self, tenant_ids: list[str] | None = None) -> dict[str, int]:
        stats = {"pointers": 0, "runs": 0, "drafts": 0, "folders": 0}
        ids = (
            tenant_ids
            if tenant_ids is not None
            else await self.deps.repo.system_tenants_with_brands()
        )
        for tenant_id in ids:
            tenant = await self.tenants.system_get_tenant(tenant_id)
            if tenant is None:
                continue
            ctx = TenantContext.system_for(tenant)
            with span("jagarupa.brandkit.reconcile", tenant=tenant_id):
                try:
                    await self._tenant(ctx, stats)
                except Exception:  # noqa: BLE001 - one tenant never blocks the others
                    logger.exception("brand reconcile failed for %s", tenant_id)
        return stats

    async def _tenant(self, ctx: TenantContext, stats: dict[str, int]) -> None:
        found = await self.deps.repo.get_brand(ctx)
        if found is None:
            return
        brand = found[0]
        latest = brand.latestVersion
        probe = latest + 1
        while probe <= latest + MAX_PROBE and await self.deps.repo.get_version(
            ctx, brand.id, probe
        ):
            probe += 1
        existing_latest = probe - 1
        run_active = await self.service.active_run(ctx, brand)
        draft_gone = False
        if brand.draftId:
            found_draft = await self.deps.repo.get_draft(ctx, brand.draftId)
            if found_draft is None:
                draft_gone = True
            elif await self._interrupted(ctx, found_draft[0].runId):
                # A kit run that died mid-flight (crash, restart) leaves no partial draft.
                await self.deps.repo.delete_draft(ctx, brand.draftId)
                await self.deps.blobs.delete_prefix(ctx, draft_prefix(brand.id, brand.draftId))
                draft_gone = True
        stale_run = bool(brand.activeKitRunId) and run_active is None

        if existing_latest > latest or stale_run or draft_gone:

            def repair(b: Brand) -> None:
                if existing_latest > b.latestVersion:
                    b.latestVersion = existing_latest
                    b.activeVersion = existing_latest
                if stale_run and b.activeKitRunId == brand.activeKitRunId:
                    b.activeKitRunId = None
                if draft_gone and b.draftId == brand.draftId:
                    b.draftId = None

            brand, _ = await brands.update(self.deps, ctx, repair)
            stats["pointers"] += int(existing_latest > latest)
            stats["runs"] += int(stale_run)
            stats["drafts"] += int(draft_gone)

        cutoff = iso(utcnow() - timedelta(days=ORPHAN_DRAFT_DAYS))
        live = {d.id for d in await self.deps.repo.list_drafts(ctx)}
        folders = await self.deps.blobs.list_prefixes(ctx, f"brandkits/{brand.id}/drafts")
        for draft_id, modified in folders.items():
            if draft_id in live or draft_id == brand.draftId or modified > cutoff:
                continue
            await self.deps.blobs.delete_prefix(ctx, draft_prefix(brand.id, draft_id))
            stats["folders"] += 1

    async def _interrupted(self, ctx: TenantContext, run_id: str | None) -> bool:
        runs = self.service.runs
        if not run_id or runs is None or runs.registry.get(ctx.tenant_id, run_id) is not None:
            return False
        run = await runs.runs.get(ctx, run_id)
        return run is None or (run.terminal and run.state != "succeeded")

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._loop(), name="brand-reconciler")

    async def _loop(self) -> None:
        while True:
            try:
                await self.run_once()
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001
                logger.exception("brand reconcile pass failed")
            await asyncio.sleep(INTERVAL_SECONDS)

    async def stop(self) -> None:
        task, self._task = self._task, None
        if task is None:
            return
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await task
