"""Step `logo_clean` (T028): code-only logo cleanup through the 003 segmenter, quality status and
retake tips; provisional variants are uploaded so the logo section is ready within seconds (the
render step re-renders `on_dark` with the final dark neutral)."""

from __future__ import annotations

from app.brand import logo as logo_mod
from app.brand.palette import derive
from app.brand.pipeline.state import KitState, RunEventOut


async def run(state: KitState) -> list[RunEventOut]:
    if state.logo_image is None or state.logo_asset is None:
        return []
    rules = state.deps.catalogs.tips["logoQuality"]
    source = state.logo_rgba if state.logo_rgba is not None else state.logo_image
    result = await logo_mod.clean(source, state.deps.library.ai.segmenter, rules)
    if result.segmented:
        state.segmentations += 1
    state.logo = result
    if result.rgba is None:
        return []
    provisional_dark = derive("#555555")["neutral_dark"]
    refs = {}
    for name, data in logo_mod.variants(result.rgba, provisional_dark).items():
        refs[name] = await state.put_file(f"logo_{_file(name)}.png", data, "image/png")
    profile_logo = {
        "source": "upload",
        "assetId": state.logo_asset.id,
        "quality": result.quality,
        "lettering": "none",
    }

    def change(draft) -> None:
        draft.files.logo.update(refs)
        draft.profile["logo"] = profile_logo
        state.mark(draft, "logo", "warning" if result.tips else "ready")

    await state.save_draft(change)
    return [state.section_event("logo", ["logo.needs_retake"] if result.tips else None)]


def _file(name: str) -> str:
    return {
        "primary": "primary",
        "onDark": "on_dark",
        "monoWhite": "mono_white",
        "monoBlack": "mono_black",
    }[name]
