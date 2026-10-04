"""References executor (T029, T049, FR-022 to FR-024, FR-048, edge case "deleted asset").

Per run, in priority order: (1) the chosen product's best ready cutout, (2) up to 2 style
references (best on-brand library photos similar to the product in lifestyle, store or background
categories; with 011, pinned and style memory approved base images come first), (3) one
store photo when "Pakai foto toko saya" is on; truncated to the served engine's reference limit
in that order. Never a `logo`, never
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
    import asyncio

    from app.campaign.composite import trim_cutout

    raw = await library.blobs.get(ctx, chosen.cutout.file)
    # One tight product box for every later step: the composite box, the Guardian fidelity crop
    # and the Composer re-paste all assume the cutout has no transparent border.
    state.cutout, state.cutout_wh = await asyncio.to_thread(trim_cutout, raw)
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


async def _campaign_style(
    state: CampaignState, slots: int
) -> tuple[list[tuple[dict[str, Any], str]], str]:
    """011 FR-042: pinned base images, then style memory (approved base images of the brand via
    `find_similar_assets` through MCP, in-process fallback). Returns `(record, source)` pairs and
    the path used (`mcp` or `in_process`). Only `base` role records are ever returned (FR-043)."""
    services = state.deps.campaign_library
    if services is None or slots <= 0:
        return [], "in_process"
    library = services.library
    pins = list(state.admission.style_refs if state.admission else [])
    picked: list[tuple[dict[str, Any], str]] = []
    records = await library.records(state.ctx, [p["assetId"] for p in pins])
    for pin in pins[:slots]:
        record = records.get(pin["assetId"])
        if record is not None and record.get("approvedRole") == "base":
            picked.append((record, "pinned"))
    via = "in_process"
    brand_id = state.brand.brand_id if state.brand else ""
    # The MCP tool route reads the brand from the stored run (never from tool arguments), so
    # the brand snapshot id must be persisted before style memory searches.
    await state.save_run()
    if state.brief.styleMemory and len(picked) < slots:
        from app.campaign_library.style_memory import StyleBrief, StyleMemory

        async def finder(ctx: Any, args: dict[str, Any]) -> dict[str, Any]:
            nonlocal via
            output, used = await services.find_similar(
                ctx, args, run_id=state.run_id, brand_id=brand_id or None
            )
            via = used
            return output

        product = state.brand.product if state.brand else {}
        memory = await StyleMemory(library).pick(
            state.ctx,
            StyleBrief(
                brand_id=brand_id,
                sku_id=state.brief.productSkuClusterId,
                occasion=state.brief.occasion or "",
                channel_ids=tuple(state.brief.channels),
                preset_id=state.brief.presetId,
                product_name=str((product or {}).get("name") or ""),
            ),
            slots - len(picked),
            exclude_ids={r["id"] for r, _ in picked},
            finder=finder,
        )
        more = await library.records(state.ctx, [m["assetId"] for m in memory])
        for ref in memory:
            record = more.get(ref["assetId"])
            if record is not None and record.get("approvedRole") == "base":
                picked.append((record, "memory"))
    return picked[:slots], via


async def _style_and_store(state: CampaignState, wctx: WorkflowContext, max_refs: int) -> None:
    deps = state.deps
    library = deps.library
    assert library is not None
    room = max(0, max_refs - len(state.references))
    slots = min(MAX_STYLE, room)
    campaign_style, via = await _campaign_style(state, slots)
    picked: list[tuple[Any, str]] = []
    if len(campaign_style) < slots:
        style = await _similar(state, STYLE_CATEGORIES, MAX_STYLE)
        picked.extend((a, "style") for a in style[: slots - len(campaign_style)])
    room -= len(picked) + len(campaign_style)
    if state.brief.useStorePhotos and room > 0:
        taken = {a.id for a, _ in picked}
        store = [a for a in await _similar(state, STORE_CATEGORIES, 2) if a.id not in taken]
        picked.extend((a, "store") for a in store[:1])
    if not picked and not campaign_style:
        return
    docs = [
        {"source": f"library:{a.id}", "text": _verbalization(a) or a.category, "id": a.id}
        for a, _ in picked
    ] + [
        {
            "source": f"campaign:{r['id']}",
            "text": _campaign_caption(r),
            "id": r["id"],
        }
        for r, _ in campaign_style
    ]
    kept_ids: set[str] = set()  # fail closed without a G3 guard
    if deps.g3 is not None:

        async def emit(event_type: str, data: dict) -> None:
            await out(wctx, state, ProgressEvent(event_type, data))

        kept = await deps.g3.screen_documents(
            state.ctx, state.run_id, docs, emit, category="library"
        )
        kept_ids = {d["id"] for d in kept}
    style_refs: list[dict[str, Any]] = []
    for record, source in campaign_style:
        # Images are used even when the caption was dropped by G3; only the text is withheld.
        data = await _campaign_bytes(state, record)
        if data is None:
            continue
        state.style_refs[record["id"]] = data
        state.references.append(ReferenceItem(assetId=record["id"], role="style"))
        style_refs.append(
            {
                "assetId": record["id"],
                "campaignId": str(record.get("campaignId") or ""),
                "source": source,
                "rank": len(style_refs) + 1,
            }
        )
        if record["id"] in kept_ids:
            note = next(d for d in docs if d["id"] == record["id"])
            state.reference_notes.append({"source": note["source"], "text": note["text"]})
    for asset, role in picked:
        if asset.id not in kept_ids:
            continue
        try:
            data = await library.blobs.get(state.ctx, asset.files.working)
        except JrError:
            continue
        state.style_refs[asset.id] = data
        state.references.append(ReferenceItem(assetId=asset.id, role=role))
        if role == "style" and len(style_refs) < MAX_STYLE:
            style_refs.append(
                {"assetId": asset.id, "source": "library_fallback", "rank": len(style_refs) + 1}
            )
        note = next((d for d in docs if d["id"] == asset.id), None)
        if note is not None:
            state.reference_notes.append({"source": note["source"], "text": note["text"]})
    await _record_style_refs(state, wctx, style_refs, via)


def _campaign_caption(record: dict[str, Any]) -> str:
    desc = record.get("description") or {}
    text = desc.get("captionEn") or desc.get("captionId") or record.get("campaignLabel") or ""
    return str(text)[:600]


async def _campaign_bytes(state: CampaignState, record: dict[str, Any]) -> bytes | None:
    from app.library.models import FileRef

    library = state.deps.library
    ref = (record.get("files") or {}).get("working")
    if library is None or not ref:
        return None
    try:
        return await library.blobs.get(state.ctx, FileRef.model_validate(ref))
    except (JrError, ValueError):
        return None


async def _record_style_refs(
    state: CampaignState, wctx: WorkflowContext, refs: list[dict[str, Any]], via: str
) -> None:
    """Run `campaign.styleRefs`, event `campaign.style_refs_selected`, audit (FR-044, FR-045)."""
    campaign_refs = [r for r in refs if r["source"] in ("pinned", "memory")]
    state.campaign["styleRefs"] = refs
    if not refs:
        return
    event_refs = [
        {k: v for k, v in r.items() if k in ("assetId", "campaignId", "source", "rank") and v}
        for r in refs
    ]
    await out(
        wctx,
        state,
        ProgressEvent(
            "campaign.style_refs_selected",
            {"refs": event_refs, "styleMemory": bool(state.brief.styleMemory), "via": via},
        ),
    )
    if campaign_refs:
        await state.deps.audit.record(
            state.ctx,
            "campaign.style_refs_used",
            target=f"run:{state.run_id}",
            after={
                "runId": state.run_id,
                "refs": [{"assetId": r["assetId"], "source": r["source"]} for r in campaign_refs],
            },
        )


def _campaign_ids(state: CampaignState) -> set[str]:
    return {
        r["assetId"]
        for r in state.campaign.get("styleRefs") or []
        if r.get("source") in ("pinned", "memory")
    }


async def live_references(state: CampaignState) -> list[ReferenceItem]:
    """References still usable for a later loop: deleted or no longer eligible assets drop out
    (their bytes stay in the run snapshot for audit, but are not sent again)."""
    library = state.deps.library
    if library is None:
        return list(state.references)
    ids = [
        r.assetId
        for r in state.references
        if r.role in ("style", "store", "prop") and r.assetId not in _campaign_ids(state)
    ]
    if not ids:
        return list(state.references)
    records = {a.id: a for a, _ in await library.repo.get_assets(state.ctx, ids)}
    live = []
    for ref in state.references:
        if ref.assetId in _campaign_ids(state):
            live.append(ref)
            continue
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
    campaign = _campaign_ids(state)
    params: dict[str, str | int | bool] = {
        "count": len(state.references),
        "fallback": any(
            r.role in ("style", "store") and r.assetId not in campaign for r in state.references
        ),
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
