"""Product clusters (T044, research R8), fan-in step. Product and packaging primaries without a
product join an existing cluster (kNN neighbours' clusters plus clusters of same-batch assets)
when the mean image cosine to its members >= `imageCosJoin` and the product-name token set ratio
>= `nameSimMin`, or the cosine alone >= `imageCosAlone`; the rest are grouped inside the batch
with the same rules into new `sku-<ulid>` clusters. User-set memberships are hard constraints;
user-edited clusters can still receive new members (FR-022, FR-023)."""

from __future__ import annotations

import logging
from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from rapidfuzz import fuzz

from app.core.ids import iso, ulid
from app.library.models import SkuClusterDoc
from app.library.pipeline.dedupe import cosine
from app.library.pipeline.state import AssetWork, RunState

if TYPE_CHECKING:
    from app.library.models import LibraryAsset

logger = logging.getLogger(__name__)
MEMBER_SAMPLE = 12
# Without an image vector only a near-identical product name may join (no visual evidence).
NAME_ONLY_MIN = 0.95


def name_similarity(a: str | None, b: str | None) -> float:
    if not a or not b:
        return 0.0
    return fuzz.token_set_ratio(a.lower(), b.lower()) / 100.0


def _usable_product(state: RunState, w: AssetWork) -> bool:
    a = w.asset
    return (
        not w.skipped
        and a.status in ("ready", "needs_review")
        and a.duplicate.isPrimary
        and state.deps.config.is_product(a.category)
    )


def _joins(state: RunState, mean_cos: float | None, name_sim: float) -> bool:
    cfg = state.deps.config.clusters
    if mean_cos is None:
        return name_sim >= NAME_ONLY_MIN
    return (mean_cos >= cfg.imageCosJoin and name_sim >= cfg.nameSimMin) or (
        mean_cos >= cfg.imageCosAlone
    )


@dataclass
class _ClusterView:
    id: str
    names: list[str] = field(default_factory=list)
    cosines: list[float] = field(default_factory=list)


async def _existing_candidates(state: RunState, work: AssetWork) -> dict[str, _ClusterView]:
    deps, ctx = state.deps, state.ctx
    views: dict[str, _ClusterView] = {}
    vector = work.image_vector
    if vector is not None:
        hits = await deps.search.knn_image(
            ctx,
            vector,
            k=deps.config.clusters.knn,
            categories=tuple(deps.config.productCategories),
            exclude_ids=state.batch_ids(),
        )
        neighbours = await deps.repo.get_assets(ctx, [h.asset_id for h in hits])
        for neighbour, _ in neighbours:
            if neighbour.skuClusterId:
                views.setdefault(neighbour.skuClusterId, _ClusterView(neighbour.skuClusterId))
        for sku_id, view in views.items():
            got = await deps.repo.get_cluster(ctx, sku_id)
            if got is None or got[0].mergedInto:
                view.cosines = []
                continue
            view.names.append(got[0].name)
            members = [
                m
                for m in await deps.repo.list_cluster_members(ctx, sku_id)
                if m.duplicate.isPrimary and m.status in ("ready", "needs_review")
            ][:MEMBER_SAMPLE]
            for member in members:
                if member.productName:
                    view.names.append(member.productName)
                other = await deps.search.get_image_vector(ctx, member.id)
                cos = cosine(vector, other)
                if cos is not None:
                    view.cosines.append(cos)
    for other in state.works.values():
        if other is work or not other.asset.skuClusterId or not _usable_product(state, other):
            continue
        view = views.setdefault(other.asset.skuClusterId, _ClusterView(other.asset.skuClusterId))
        if other.asset.productName:
            view.names.append(other.asset.productName)
        cos = cosine(vector, other.image_vector)
        if cos is not None:
            view.cosines.append(cos)
    return views


async def _join_existing(state: RunState, work: AssetWork) -> str | None:
    best: tuple[float, str] | None = None
    name = work.asset.productName
    views = await _existing_candidates(state, work)
    for view in views.values():
        if work.image_vector is not None and not view.cosines:
            continue
        mean_cos = sum(view.cosines) / len(view.cosines) if view.cosines else None
        sim = max((name_similarity(name, n) for n in view.names), default=0.0)
        if _joins(state, mean_cos, sim):
            rank = mean_cos if mean_cos is not None else sim
            if best is None or rank > best[0]:
                best = (rank, view.id)
    return best[1] if best else None


def _group_names(members: list[AssetWork]) -> list[str]:
    return [m.asset.productName for m in members if m.asset.productName]


def _suggest_name(members: list[LibraryAsset]) -> str:
    names = [m.productName.strip() for m in members if m.productName and m.productName.strip()]
    if names:
        return Counter(names).most_common(1)[0][0][:80]
    for m in members:
        if m.description and m.description.captionId:
            words = m.description.captionId.rstrip(".").split()[:4]
            if words:
                return " ".join(words)[:80]
    return "Produk"


def _variants(members: list[LibraryAsset]) -> list[str]:
    out: list[str] = []
    for m in members:
        if m.variant and m.variant not in out:
            out.append(m.variant)
    return out


def _cover(members: list[LibraryAsset]) -> str | None:
    """Highest quality member; ties go to the earliest."""
    if not members:
        return None
    return min(
        members, key=lambda m: (-(m.quality.score if m.quality else -1), m.createdAt, m.id)
    ).id


def _group_in_batch(state: RunState, pending: list[AssetWork]) -> list[list[AssetWork]]:
    groups: list[list[AssetWork]] = []
    for work in pending:
        best: tuple[float, int] | None = None
        for index, group in enumerate(groups):
            cosines = [
                c
                for c in (cosine(work.image_vector, m.image_vector) for m in group)
                if c is not None
            ]
            mean_cos = sum(cosines) / len(cosines) if cosines else None
            sim = max(
                (name_similarity(work.asset.productName, n) for n in _group_names(group)),
                default=0.0,
            )
            if _joins(state, mean_cos, sim):
                rank = mean_cos if mean_cos is not None else sim
                if best is None or rank > best[0]:
                    best = (rank, index)
        if best is None:
            groups.append([work])
        else:
            groups[best[1]].append(work)
    return groups


async def assign_clusters(state: RunState) -> None:
    """Assign products; create new clusters; record every touched cluster for refresh."""
    deps, ctx = state.deps, state.ctx
    pending: list[AssetWork] = []
    for asset_id in state.order:
        work = state.works.get(asset_id)
        if work is None:
            continue
        asset = work.asset
        if not _usable_product(state, work):
            if (
                asset.skuClusterId
                and not deps.config.is_product(asset.category)
                and "skuClusterId" not in asset.userEdited
            ):
                state.touched_clusters.add(asset.skuClusterId)
                asset.skuClusterId = None
            continue
        if asset.skuClusterId:
            got = await deps.repo.get_cluster(ctx, asset.skuClusterId)
            if got is not None or "skuClusterId" in asset.userEdited:
                state.touched_clusters.add(asset.skuClusterId)
                continue
            asset.skuClusterId = None
        joined = await _join_existing(state, work)
        if joined:
            asset.skuClusterId = joined
            state.touched_clusters.add(joined)
        else:
            pending.append(work)

    now = iso()
    for group in _group_in_batch(state, pending):
        members = [w.asset for w in group]
        sku_id = f"sku-{ulid()}"
        doc = SkuClusterDoc(
            id=sku_id,
            tenantId=ctx.tenant_id,
            name=_suggest_name(members),
            variants=_variants(members),
            coverAssetId=_cover(members),
            memberCount=len(members),
            createdAt=now,
            updatedAt=now,
        )
        await deps.repo.create_cluster(ctx, doc)
        for member in members:
            member.skuClusterId = sku_id
        state.touched_clusters.add(sku_id)


async def refresh_clusters(state: RunState) -> int:
    """Recompute memberCount, variants and cover (unless user-set) from stored records; delete
    clusters left empty. Returns the number of live touched clusters."""
    deps, ctx = state.deps, state.ctx
    live = 0
    for sku_id in sorted(state.touched_clusters):
        got = await deps.repo.get_cluster(ctx, sku_id)
        if got is None:
            continue
        cluster, etag = got
        members = [
            m
            for m in await deps.repo.list_cluster_members(ctx, sku_id)
            if m.duplicate.isPrimary and m.status in ("ready", "needs_review")
        ]
        if not members:
            await deps.repo.delete_cluster(ctx, sku_id)
            continue
        live += 1
        cluster.memberCount = len(members)
        variants = list(cluster.variants)
        for v in _variants(members):
            if v not in variants:
                variants.append(v)
        cluster.variants = [v for v in variants if any(m.variant == v for m in members)]
        member_ids = {m.id for m in members}
        if "coverAssetId" not in cluster.userEdited or cluster.coverAssetId not in member_ids:
            cluster.coverAssetId = _cover(members)
        cluster.updatedAt = iso()
        try:
            await deps.repo.replace_cluster(ctx, cluster, etag)
        except Exception:  # noqa: BLE001 - counts are recomputed on the next membership change
            logger.warning("cluster refresh of %s lost a write race", sku_id)
    return live
