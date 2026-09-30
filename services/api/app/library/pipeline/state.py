"""Per-run and per-asset working state of the ingest pipeline (in memory only).

Vectors, decoded pixels and model outputs live here for the duration of the run; the record
keeps only states and model names (no vectors in Cosmos, research R7).
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from app.core.ids import iso
from app.db.errors import PreconditionFailed
from app.library.models import Failure, IngestUsage, LibraryAsset

if TYPE_CHECKING:
    from PIL import Image

    from app.library.ports import LibraryDeps
    from app.tenancy.context import TenantContext

Sleep = Callable[[float], Awaitable[None]]


class AssetFailed(Exception):
    """Stops one asset's pipeline with a failure code (the run continues)."""

    def __init__(self, code: str, step: str) -> None:
        super().__init__(f"{step}: {code}")
        self.code = code
        self.step = step


@dataclass
class AssetWork:
    asset: LibraryAsset
    etag: str | None
    image: Image.Image | None = None
    working_jpeg: bytes | None = None
    original_size: tuple[int, int] | None = None
    blur: int = 0
    exposure: int = 0
    exposure_flags: list[str] = field(default_factory=list)
    luminance: float = 0.5
    resolution: int = 0
    framing_model: int | None = None
    framing_issues: list[str] = field(default_factory=list)
    model_tips: list[str] = field(default_factory=list)
    image_vector: list[float] | None = None
    text_vector: list[float] | None = None
    usage: IngestUsage = field(default_factory=IngestUsage)
    reason_code: str | None = None
    emitted: bool = False
    skipped: bool = False
    was_duplicate: bool = False

    @property
    def id(self) -> str:
        return self.asset.id

    @property
    def terminal_early(self) -> bool:
        return self.asset.status in ("failed", "quarantined")

    def fail(self, code: str, step: str) -> None:
        self.asset.status = "failed"
        self.asset.failure = Failure(code=code, step=step, at=iso())
        self.reason_code = code
        self.image = None


@dataclass
class RunState:
    deps: LibraryDeps
    ctx: TenantContext
    run_id: str
    total: int
    sleep: Sleep
    cancelled: Callable[[], bool]
    usage: IngestUsage = field(default_factory=IngestUsage)
    works: dict[str, AssetWork] = field(default_factory=dict)
    order: list[str] = field(default_factory=list)
    deduped: list[str] = field(default_factory=list)
    touched_clusters: set[str] = field(default_factory=set)
    dedupe_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    progress_lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    finished: int = 0
    processed: int = 0

    @property
    def user(self) -> str:
        return f"{self.ctx.tenant_id}:{self.run_id}"

    def batch_ids(self) -> tuple[str, ...]:
        return tuple(self.order)


_USER_FIELDS = ("category", "productName", "variant", "skuClusterId")


def merge_user_owned(pipeline: LibraryAsset, fresh: LibraryAsset) -> LibraryAsset:
    """Re-apply user-owned state from the latest stored record onto the pipeline's copy
    (FR-023): userEdited fields, consent decisions, not-duplicate overrides, safety confirm."""
    merged = pipeline.model_copy(deep=True)
    merged.userEdited = list(fresh.userEdited)
    for name in _USER_FIELDS:
        if name in fresh.userEdited:
            setattr(merged, name, getattr(fresh, name))
    if "tags" in fresh.userEdited and fresh.description is not None:
        if merged.description is None:
            merged.description = fresh.description.model_copy(deep=True)
        else:
            merged.description.tags = list(fresh.description.tags)
    if fresh.people.consent in ("granted", "declined"):
        merged.people.consent = fresh.people.consent
        merged.people.consentBy = fresh.people.consentBy
        merged.people.consentAt = fresh.people.consentAt
    merged.duplicate.notDuplicateOf = list(fresh.duplicate.notDuplicateOf)
    merged.safety.confirmedBy = fresh.safety.confirmedBy
    return merged


async def save(deps: LibraryDeps, ctx: TenantContext, work: AssetWork) -> None:
    """Conditional replace; on a concurrent user edit, merge user-owned fields and retry once.
    A record deleted meanwhile is left as is (the pipeline stops touching it)."""
    work.asset.updatedAt = iso()
    try:
        work.etag = await deps.repo.replace_asset(ctx, work.asset, work.etag)
        return
    except PreconditionFailed:
        latest = await deps.repo.get_asset(ctx, work.id)
    if latest is None:
        work.skipped = True
        return
    fresh, etag = latest
    if fresh.status == "deleted":
        work.asset, work.etag, work.skipped = fresh, etag, True
        return
    work.asset = merge_user_owned(work.asset, fresh)
    work.etag = await deps.repo.replace_asset(ctx, work.asset, etag)


def event_data(state: RunState, work: AssetWork, processed: int) -> dict[str, Any]:
    """`library.asset_processed` payload ($defs.libraryAssetProcessed); None fields omitted."""
    asset = work.asset
    status = asset.status if asset.status in _TERMINAL else "failed"
    data: dict[str, Any] = {"assetId": asset.id, "status": status}
    if status != "failed" or asset.description is not None:
        data["category"] = asset.category
    if asset.quality is not None and status not in ("failed", "quarantined"):
        data["qualityBand"] = asset.quality.band
    if asset.skuClusterId and status in ("ready", "needs_review"):
        data["skuClusterId"] = asset.skuClusterId
    if status == "duplicate" and asset.duplicate.primaryId:
        data["duplicateOf"] = asset.duplicate.primaryId
    if status in ("ready", "needs_review", "duplicate"):
        data["peopleConsentRequired"] = asset.people.consent == "unknown"
    if work.reason_code:
        data["reasonCode"] = work.reason_code[:64]
    data["processed"] = processed
    data["total"] = state.total
    return data


_TERMINAL = ("ready", "needs_review", "duplicate", "quarantined", "failed")
