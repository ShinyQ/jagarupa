"""Index push (T033, research R10/R11): upsert `kind: library` documents for indexable primaries
(with the in-memory vectors), remove duplicates, quarantined and failed assets. A failed push
marks `indexState: stale` so the reconciler retries; the record stays the source of truth."""

from __future__ import annotations

import logging

from app.library.pipeline.state import RunState
from app.library.search.documents import build_document, indexable

logger = logging.getLogger(__name__)


async def push_index(state: RunState) -> tuple[int, int]:
    """Returns (upserted, removed) counts; sets `indexState` on every batch asset."""
    deps, ctx = state.deps, state.ctx
    upserts, removals = [], []
    for asset_id in state.order:
        work = state.works.get(asset_id)
        if work is None or work.skipped:
            continue
        if indexable(work.asset):
            upserts.append(work)
        else:
            removals.append(work)

    if upserts:
        docs = [
            build_document(w.asset, text_vector=w.text_vector, image_vector=w.image_vector)
            for w in upserts
        ]
        try:
            await deps.search.upsert(ctx, docs)
            outcome = "current"
        except Exception as exc:  # noqa: BLE001 - reconciler re-pushes stale entries
            logger.warning("library index upsert failed: %s", type(exc).__name__)
            outcome = "stale"
        for w in upserts:
            w.asset.indexState = outcome  # type: ignore[assignment]

    if removals:
        try:
            await deps.search.delete(ctx, [w.id for w in removals])
            outcome = "none"
        except Exception as exc:  # noqa: BLE001 - reconciler removes stale entries
            logger.warning("library index delete failed: %s", type(exc).__name__)
            outcome = "stale"
        for w in removals:
            w.asset.indexState = outcome  # type: ignore[assignment]
    return len(upserts), len(removals)
