"""Duplicates (T043, research R8): near-duplicate when pHash distance <= `phashMax` and image
cosine >= `imageCosMin` (pHash <= `phashOnlyMax` alone when a vector is missing). Candidates are
same-batch assets plus the tenant's existing primaries from the index kNN (tenant filter applied
by the search client). The highest quality member is primary (ties: earliest). `notDuplicateOf`
overrides are respected; grouping never deletes files (FR-019)."""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from typing import TYPE_CHECKING

from app.core.ids import ulid
from app.db.errors import PreconditionFailed
from app.library.pipeline.metrics import phash_distance
from app.library.pipeline.state import AssetWork, RunState

if TYPE_CHECKING:
    from app.library.models import LibraryAsset
    from app.library.ports import LibraryDeps
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)


def cosine(a: list[float] | None, b: list[float] | None) -> float | None:
    if not a or not b or len(a) != len(b):
        return None
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return None
    return dot / (na * nb)


@dataclass
class _Candidate:
    asset: LibraryAsset
    cos: float | None
    work: AssetWork | None
    distance: int = 64


def _overridden(a: LibraryAsset, b: LibraryAsset) -> bool:
    return b.id in a.duplicate.notDuplicateOf or a.id in b.duplicate.notDuplicateOf


def is_near_duplicate(distance: int, cos: float | None, *, deps: LibraryDeps) -> bool:
    cfg = deps.config.duplicates
    if cos is None:
        return distance <= cfg.phashOnlyMax
    return distance <= cfg.phashMax and cos >= cfg.imageCosMin


def better(a: LibraryAsset, b: LibraryAsset) -> bool:
    """True when `a` should be primary over `b`: higher score, then earliest createdAt, then id."""
    sa = a.quality.score if a.quality else -1
    sb = b.quality.score if b.quality else -1
    if sa != sb:
        return sa > sb
    if a.createdAt != b.createdAt:
        return a.createdAt < b.createdAt
    return a.id < b.id


async def _candidates(state: RunState, work: AssetWork) -> list[_Candidate]:
    deps, ctx = state.deps, state.ctx
    out: list[_Candidate] = []
    for other_id in state.deduped:
        other = state.works[other_id]
        if other.skipped or other.terminal_early:
            continue
        out.append(_Candidate(other.asset, cosine(work.image_vector, other.image_vector), other))
    if work.image_vector is not None:
        hits = await deps.search.knn_image(
            ctx, work.image_vector, k=deps.config.duplicates.knn, exclude_ids=state.batch_ids()
        )
        loaded = {a.id: a for a, _ in await deps.repo.get_assets(ctx, [h.asset_id for h in hits])}
        for hit in hits:
            existing = loaded.get(hit.asset_id)
            if (
                existing is not None
                and existing.status in ("ready", "needs_review")
                and existing.duplicate.isPrimary
            ):
                out.append(_Candidate(existing, hit.score, None))
    return out


async def _write_existing(
    deps: LibraryDeps, ctx: TenantContext, asset_id: str, change
) -> LibraryAsset | None:
    """Apply `change(asset)` to a stored record outside the batch (conditional, one retry)."""
    for _ in range(2):
        got = await deps.repo.get_asset(ctx, asset_id)
        if got is None or got[0].status == "deleted":
            return None
        asset, etag = got
        change(asset)
        try:
            await deps.repo.replace_asset(ctx, asset, etag)
            return asset
        except PreconditionFailed:
            continue
    logger.warning("duplicate regroup of %s lost a write race", asset_id)
    return None


async def _primary_of(state: RunState, cand: _Candidate) -> tuple[LibraryAsset, AssetWork | None]:
    asset = cand.asset
    if asset.duplicate.isPrimary or not asset.duplicate.primaryId:
        return asset, cand.work
    pid = asset.duplicate.primaryId
    if pid in state.works:
        return state.works[pid].asset, state.works[pid]
    got = await state.deps.repo.get_asset(state.ctx, pid)
    if got is None:
        return asset, cand.work
    return got[0], None


def _demote(asset: LibraryAsset, primary_id: str, group_id: str) -> None:
    asset.duplicate.isPrimary = False
    asset.duplicate.primaryId = primary_id
    asset.duplicate.groupId = group_id
    asset.status = "duplicate"


async def dedupe(state: RunState, work: AssetWork) -> None:
    """Runs under `state.dedupe_lock` so same-batch decisions are serialized."""
    deps, ctx = state.deps, state.ctx
    asset = work.asset
    if asset.status in ("failed", "quarantined") or work.skipped:
        return
    if work.was_duplicate and asset.duplicate.primaryId:
        asset.status = "duplicate"
        state.deduped.append(asset.id)
        return
    best: _Candidate | None = None
    if asset.fingerprint.phash:
        for cand in await _candidates(state, work):
            if _overridden(asset, cand.asset) or not cand.asset.fingerprint.phash:
                continue
            cand.distance = phash_distance(asset.fingerprint.phash, cand.asset.fingerprint.phash)
            if is_near_duplicate(cand.distance, cand.cos, deps=deps) and (
                best is None or cand.distance < best.distance
            ):
                best = cand
    state.deduped.append(asset.id)
    if best is None:
        return

    primary, primary_work = await _primary_of(state, best)
    if primary.id == asset.id or _overridden(asset, primary):
        return
    group_id = primary.duplicate.groupId or asset.duplicate.groupId or f"dg-{ulid()}"
    if not better(asset, primary):
        _demote(asset, primary.id, group_id)
        if primary.duplicate.groupId != group_id:
            if primary_work is not None:
                primary.duplicate.groupId = group_id
            else:
                await _write_existing(
                    deps, ctx, primary.id, lambda a: setattr(a.duplicate, "groupId", group_id)
                )
        return

    # The new asset beats the current primary: it takes over the group (and its product).
    asset.duplicate.isPrimary = True
    asset.duplicate.primaryId = None
    asset.duplicate.groupId = group_id
    if (
        primary.skuClusterId
        and "skuClusterId" not in asset.userEdited
        and deps.config.is_product(asset.category)
    ):
        asset.skuClusterId = primary.skuClusterId
    if primary.skuClusterId:
        state.touched_clusters.add(primary.skuClusterId)
    for other in state.works.values():
        if other.asset.id != asset.id and (
            other.asset.id == primary.id or other.asset.duplicate.primaryId == primary.id
        ):
            _demote(other.asset, asset.id, group_id)
    if primary_work is None:
        members = [primary.id]
        if primary.duplicate.groupId:
            members += [
                m.id
                for m in await deps.repo.list_duplicate_group(ctx, primary.duplicate.groupId)
                if m.id != primary.id and m.id not in state.works
            ]
        index_state = "none"
        try:
            await deps.search.delete(ctx, members)
        except Exception:  # noqa: BLE001 - the reconciler removes stale entries
            logger.warning("index delete of demoted primary %s failed", primary.id)
            index_state = "stale"

        def change(a: LibraryAsset) -> None:
            _demote(a, asset.id, group_id)
            a.indexState = index_state  # type: ignore[assignment]

        for member_id in members:
            await _write_existing(deps, ctx, member_id, change)
