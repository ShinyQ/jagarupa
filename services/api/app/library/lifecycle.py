"""Ingest lifecycle helpers: recover assets left in `uploaded` / `processing` when their latest
ingest run ended without finishing them (cancel before start, orphan cancel, workflow crash,
api restart). Used by the workflow, the reconciler and `reingest`."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from app.core.ids import iso, utcnow
from app.db.errors import PreconditionFailed
from app.library.models import Failure, LibraryAsset

if TYPE_CHECKING:
    from app.library.ports import LibraryRepository
    from app.runs.service import RunService
    from app.tenancy.context import TenantContext

STUCK_STATUSES = ("uploaded", "processing")
INTERRUPTED = "ingest_interrupted"
# A run id is linked on the asset just before the run document is created (commit, reingest).
MISSING_RUN_GRACE = timedelta(minutes=5)


def _parse(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def is_stuck_candidate(asset: LibraryAsset) -> bool:
    return asset.status in STUCK_STATUSES and bool(asset.lineage.runIds)


async def latest_run_finished(
    runs: RunService | None, ctx: TenantContext, asset: LibraryAsset
) -> bool:
    """True when the asset's latest ingest run is terminal (or its document never appeared
    within the grace period) and the run is not active in this process."""
    if runs is None or not asset.lineage.runIds:
        return False
    run_id = asset.lineage.runIds[-1]
    if runs.registry.get(ctx.tenant_id, run_id) is not None:
        return False
    run = await runs.runs.get(ctx, run_id)
    if run is None:
        updated = _parse(asset.updatedAt)
        return updated is not None and utcnow() - updated >= MISSING_RUN_GRACE
    return run.terminal


async def fail_interrupted(
    repo: LibraryRepository, ctx: TenantContext, asset_ids: Iterable[str], run_id: str
) -> list[str]:
    """Mark assets of `run_id` that are still `uploaded`/`processing` as failed
    (`ingest_interrupted`). Assets already linked to a newer run are left alone."""
    failed: list[str] = []
    for asset_id in dict.fromkeys(asset_ids):
        for _ in range(3):
            found = await repo.get_asset(ctx, asset_id)
            if found is None:
                break
            asset, etag = found
            runs = asset.lineage.runIds
            if asset.status not in STUCK_STATUSES or not runs or runs[-1] != run_id:
                break
            asset.status = "failed"
            asset.failure = Failure(code=INTERRUPTED, step="ingest", at=iso())
            asset.updatedAt = iso()
            try:
                await repo.replace_asset(ctx, asset, etag)
                failed.append(asset_id)
                break
            except PreconditionFailed:
                continue
    return failed
