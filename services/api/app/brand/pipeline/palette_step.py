"""Step `palette` (T029): foreground-weighted palette in code plus the swatch strip image."""

from __future__ import annotations

from app.brand import palette as palette_mod
from app.brand.pipeline.state import KitState


async def run(state: KitState) -> None:
    sources: list[palette_mod.Source] = []
    if state.logo is not None and state.logo.rgba is not None:
        rgba = state.logo.rgba
        sources.append(
            palette_mod.Source(image=rgba.convert("RGB"), mask=rgba.getchannel("A"), origin="logo")
        )
    elif state.logo_image is not None:
        sources.append(palette_mod.Source(image=state.logo_image, mask=None, origin="logo"))
    for product in state.products:
        sources.append(palette_mod.Source(image=product.image, mask=product.mask, origin="product"))
    fallback = [c.hex for p in state.products for c in p.asset.dominantColors][:8]
    result = palette_mod.extract(sources, fallback_hexes=fallback or None)
    state.palette = result
    ref = await state.put_file("swatches.png", result.swatch_png, "image/png")

    def change(draft) -> None:
        draft.files.swatches = ref

    await state.save_draft(change)
