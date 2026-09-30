"""References executor (T029, T049, FR-022 to FR-024, FR-048, edge case "deleted asset").

Per run, in priority order: (1) the chosen product's best ready cutout, (2) up to 2 style
references (best on-brand library photos similar to the product in lifestyle, store or background
categories; approved final assets once 010 exists), (3) one store photo when "Pakai foto toko saya"
is on; truncated to the served engine's reference limit in that order. Never a `logo`, never
assets without granted consent, not ready, safety-flagged or non-primary (library composition
eligibility), only through tenant-scoped library services. Library verbalizations that reach the
Art Director pass G3 first. The selection (bytes included) is snapshotted for the whole run;
assets deleted after selection are not used in later loops (`live_references`)."""

from __future__ import annotations

import logging
from typing import Any

from agent_framework import Executor, WorkflowContext, handler

from app.campaign import plan, shot_spec
from app.campaign.events import ProgressEvent
from app.campaign.executors.common import guard, out, step
from app.campaign.executors.state import BrandDone, CampaignState, RefsDone, StepFailed
from app.campaign.models import ReferenceItem
from app.core.errors import JrError

logger = logging.getLogger(__name__)

STYLE_CATEGORIES = ["lifestyle", "store_interior", "store_front", "background"]
STORE_CATEGORIES = ["store_front", "store_interior"]
MAX_STYLE = 2
FORBIDDEN_CATEGORIES = frozenset({"logo"})
# Approved final assets arrive with 010; until then style references are library photos.
APPROVED_ASSETS_AVAILABLE = False


def _eligible(asset: Any, tenant_id: str) -> bool:
    return (
        asset is not None
        and asset.tenantId == tenant_id
        and asset.category not in FORBIDDEN_CATEGORIES
        and asset.composition_eligible
    )


async def _product(state: CampaignState) -> None:
    deps = state.deps
    library = deps.library
    if library is None:
        raise StepFailed("PRODUCT_NOT_READY")
    ctx = state.ctx
    sku = state.brief.productSkuClusterId
    preferred = (state.admission.product.get("assetId") if state.admission else None) or (
        state.brief.productAssetId
    )
    members = [
        a for a in await library.repo.list_cluster_members(ctx, sku) if _eligible(a, ctx.tenant_id)
    ]
    ready = [a for a in members if a.cutout.status == "ready" and a.cutout.file is not None]
    chosen = next((a for a in ready if a.id == preferred), None) or (
        max(ready, key=lambda a: (a.quality.score if a.quality else 0, a.id)) if ready else None
    )
    if chosen is None:
        if state.generative:
            raise StepFailed("PRODUCT_NOT_READY")
        fallback = next((a for a in members if a.id == preferred), members[0] if members else None)
        state.product = {"skuClusterId": sku, "assetId": fallback.id if fallback else None}
        return
    import io

    from PIL import Image

    state.cutout = await library.blobs.get(ctx, chosen.cutout.file)
    with Image.open(io.BytesIO(state.cutout)) as img:
        state.cutout_wh = img.size
    desc = chosen.description
    state.product = {
        "skuClusterId": sku,
        "assetId": chosen.id,
        "category": chosen.category,
        # FR-026: camera angle of the product photo, from the 003 verbalization (None: unknown).
        "angle": shot_spec.cutout_angle(
            [desc.scene, desc.captionEn, desc.captionId, *desc.tags] if desc else []
        ),
    }
    state.references.append(
        ReferenceItem(assetId=chosen.id, role="product_cutout", cutoutId=chosen.id)
    )


def _verbalization(asset: Any) -> str:
    desc = asset.description
    if desc is None:
        return ""
    bits = [desc.captionEn or desc.captionId or "", ", ".join(desc.tags or [])]
    if desc.scene:
        bits.append(desc.scene)
    return ". ".join(b for b in bits if b)[:600]


async def _similar(state: CampaignState, categories: list[str], limit: int) -> list[Any]:
    library = state.deps.library
    assert library is not None
    anchor = state.product.get("assetId")
    try:
        found = await library.find_similar(
            state.ctx,
            asset_id=anchor,
            text=None if anchor else "foto produk UMKM",
            categories=categories,
            composition_eligible=True,
            limit=limit * 2,
        )
    except JrError as exc:
        logger.info("style reference search skipped: %s", exc.code)
        return []
    ids = [s.id for s in found.items if s.category not in FORBIDDEN_CATEGORIES]
    records = {a.id: a for a, _ in await library.repo.get_assets(state.ctx, ids)}
    out_assets = []
    for asset_id in ids:
        asset = records.get(asset_id)
        if _eligible(asset, state.ctx.tenant_id) and asset.files.working is not None:
            out_assets.append(asset)
        if len(out_assets) >= limit:
            break
    return out_assets


async def _style_and_store(state: CampaignState, wctx: WorkflowContext, max_refs: int) -> None:
    deps = state.deps
    library = deps.library
    assert library is not None
    picked: list[tuple[Any, str]] = []
    room = max(0, max_refs - len(state.references))
    style = await _similar(state, STYLE_CATEGORIES, MAX_STYLE) if room else []
    picked.extend((a, "style") for a in style[: min(MAX_STYLE, room)])
    room -= len(picked)
    if state.brief.useStorePhotos and room > 0:
        taken = {a.id for a, _ in picked}
        store = [a for a in await _similar(state, STORE_CATEGORIES, 2) if a.id not in taken]
        picked.extend((a, "store") for a in store[:1])
    if not picked:
        return
    docs = [
        {"source": f"library:{a.id}", "text": _verbalization(a) or a.category, "id": a.id}
        for a, _ in picked
    ]
    kept_ids: set[str] = set()  # fail closed without a G3 guard
    if deps.g3 is not None:

        async def emit(event_type: str, data: dict) -> None:
            await out(wctx, state, ProgressEvent(event_type, data))

        kept = await deps.g3.screen_documents(
            state.ctx, state.run_id, docs, emit, category="library"
        )
        kept_ids = {d["id"] for d in kept}
    for asset, role in picked:
        if asset.id not in kept_ids:
            continue
        try:
            data = await library.blobs.get(state.ctx, asset.files.working)
        except JrError:
            continue
        state.style_refs[asset.id] = data
        state.references.append(ReferenceItem(assetId=asset.id, role=role))
        note = next((d for d in docs if d["id"] == asset.id), None)
        if note is not None:
            state.reference_notes.append({"source": note["source"], "text": note["text"]})


async def live_references(state: CampaignState) -> list[ReferenceItem]:
    """References still usable for a later loop: deleted or no longer eligible assets drop out
    (their bytes stay in the run snapshot for audit, but are not sent again)."""
    library = state.deps.library
    if library is None:
        return list(state.references)
    ids = [r.assetId for r in state.references if r.role in ("style", "store", "prop")]
    if not ids:
        return list(state.references)
    records = {a.id: a for a, _ in await library.repo.get_assets(state.ctx, ids)}
    live = []
    for ref in state.references:
        if ref.role in ("style", "store", "prop"):
            asset = records.get(ref.assetId)
            if asset is None or asset.status == "deleted" or not asset.composition_eligible:
                state.style_refs.pop(ref.assetId, None)
                continue
        live.append(ref)
    state.references = live
    return live


async def run_references(state: CampaignState, wctx: WorkflowContext) -> None:
    await step(wctx, state, "references", "started")
    state.generative = not plan.skips_generation(state.brief.channels)
    await _product(state)
    max_refs = 0
    if state.generative and state.deps.images is not None and state.run.image is not None:
        max_refs = state.deps.images.capabilities(
            state.run.image["servedEngine"]
        ).max_reference_images
        await _style_and_store(state, wctx, max_refs)
    state.references = state.references[: max(1, max_refs)] if state.generative else []
    await step(
        wctx,
        state,
        "references",
        "completed" if state.generative else "skipped",
        params=reference_params(state),
    )


def reference_params(state: CampaignState) -> dict[str, str | int | bool]:
    """Timeline params: `count`, `fallback` (library photos used because no approved final
    assets exist yet, 010) and `ref1`..`ref6` as `<role>:<assetId>` (at most 8 flat params)."""
    params: dict[str, str | int | bool] = {
        "count": len(state.references),
        "fallback": not APPROVED_ASSETS_AVAILABLE
        and any(r.role in ("style", "store") for r in state.references),
    }
    for i, ref in enumerate(state.references[:6], start=1):
        params[f"ref{i}"] = f"{ref.role}:{ref.assetId}"
    return params


class ReferencesExecutor(Executor):
    def __init__(self, state: CampaignState) -> None:
        super().__init__(id="references")
        self.state = state

    @handler
    async def run(self, msg: BrandDone, ctx: WorkflowContext[RefsDone, ProgressEvent]) -> None:
        state = self.state
        await guard(state, "references", run_references(state, ctx))
        if not state.stopped():
            await ctx.send_message(RefsDone(generative=state.generative))
