"""Step `prepare` (T027): re-check eligibility at start (other-tenant or changed assets look
missing), load working copies at most 1536 px and cutout alphas from 003 storage, open the draft."""

from __future__ import annotations

import io

from PIL import Image

from app.brand import brands
from app.brand.inputs import is_logo, is_product
from app.brand.models import BrandKitDraft, SectionState
from app.brand.pipeline.state import KitFailure, KitState, ProductInput, jpeg_bytes
from app.brand.storage import draft_prefix
from app.core.errors import JrError
from app.core.ids import iso, ulid


async def _image(state: KitState, ref, long_edge: int) -> Image.Image:
    data = await state.deps.library.blobs.get(state.ctx, ref)
    with Image.open(io.BytesIO(data)) as img:
        img.load()
        out = img.convert("RGBA") if img.mode in ("RGBA", "LA", "P") else img.convert("RGB")
    out.thumbnail((long_edge, long_edge), Image.Resampling.LANCZOS)
    return out


async def load_inputs(state: KitState) -> None:
    deps, ctx, data = state.deps, state.ctx, state.data
    long_edge = deps.catalogs.limit("workingLongEdge")
    ids = list(data.productAssetIds) + (
        [data.logoAssetId] if data.logoAssetId and not data.noLogo else []
    )
    found = {a.id: a for a, _ in await deps.library.repo.get_assets(ctx, ids)}
    if data.logoAssetId and not data.noLogo:
        logo = found.get(data.logoAssetId)
        if logo is not None and is_logo(logo) and logo.files.working is not None:
            state.logo_asset = logo
            image = await _image(state, logo.files.working, long_edge)
            if image.mode == "RGBA":
                # Transparent logos are flattened on white for the model and the palette fallback.
                state.logo_rgba = image
                flat = Image.new("RGB", image.size, (255, 255, 255))
                flat.paste(image, mask=image.getchannel("A"))
                state.logo_image = flat
            else:
                state.logo_image = image.convert("RGB")
    for asset_id in data.productAssetIds:
        asset = found.get(asset_id)
        if asset is None or not is_product(asset):
            continue
        try:
            image = (await _image(state, asset.files.working, long_edge)).convert("RGB")
        except JrError:
            continue
        mask = None
        if asset.cutout.file is not None and asset.cutout.status in ("ready", "needs_review"):
            try:
                cut = await _image(state, asset.cutout.file, long_edge)
                if cut.mode == "RGBA":
                    mask = cut.getchannel("A").resize(image.size, Image.Resampling.BILINEAR)
            except JrError:
                mask = None
        state.products.append(
            ProductInput(
                asset=asset,
                image=image,
                mask=mask,
                jpeg=jpeg_bytes(image, deps.catalogs.limit("modelLongEdge")),
            )
        )
    if len(state.products) < deps.catalogs.limit("minProducts"):
        raise KitFailure("BRANDKIT_INPUT_INELIGIBLE")


async def open_draft(state: KitState) -> None:
    """Create the draft at the start so the kit card can fill live; replace an older draft."""
    deps, ctx = state.deps, state.ctx
    now = iso()
    draft = BrandKitDraft(
        id=f"bkd-{ulid()}",
        tenantId=ctx.tenant_id,
        brandId=state.brand_id,
        profile={},
        rubric={},
        rulesPacks=[],
        sectionState={
            s: SectionState(status="pending")
            for s in (
                "logo",
                "palette",
                "typography",
                "tone",
                "photography",
                "presets",
                "do_dont",
                "rubric",
            )
        },
        runId=state.run_id,
        createdBy=ctx.user_id,
        createdAt=now,
        updatedAt=now,
    )
    brand, _ = await brands.get_or_create(deps, ctx)
    draft.basedOnVersion = brand.activeVersion
    state.draft_etag = await deps.repo.create_draft(ctx, draft)
    state.draft = draft
    old: list[str] = []

    def point(b) -> None:
        old.clear()
        if b.draftId and b.draftId != draft.id:
            old.append(b.draftId)
        b.draftId = draft.id

    await brands.update(deps, ctx, point)
    for old_id in old:
        await deps.repo.delete_draft(ctx, old_id)
        await deps.blobs.delete_prefix(ctx, draft_prefix(state.brand_id, old_id))
