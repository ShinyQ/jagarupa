"""Step `render` (T033, T034, T054): final logo variants with the dark neutral (or the wordmark
when there is no logo), 512 px preset previews graded in code on one product working copy,
diff markers against the active version, then the final draft write and section events."""

from __future__ import annotations

import io

from PIL import Image

from app.brand import brands, lut
from app.brand import logo as logo_mod
from app.brand.pipeline.logo_clean import _file
from app.brand.pipeline.state import KitState, RunEventOut
from app.brand.sections import changed_sections


def _preview(image: Image.Image, recipe: dict, paper_hex: str | None, edge: int) -> bytes:
    img = image.convert("RGB")
    img.thumbnail((edge, edge), Image.Resampling.LANCZOS)
    graded = lut.apply(img, recipe, seed=7)
    if paper_hex and recipe.get("base") == "brand_paper":
        canvas = Image.new("RGB", (edge, edge), paper_hex)
        canvas.paste(graded, ((edge - graded.width) // 2, (edge - graded.height) // 2))
        graded = canvas
    buf = io.BytesIO()
    graded.save(buf, "JPEG", quality=82)
    return buf.getvalue()


async def run(state: KitState) -> list[RunEventOut]:
    deps = state.deps
    assert state.composed is not None and state.draft is not None
    profile = state.composed.profile
    colors = {c["key"]: c for c in profile["palette"]["colors"]}
    dark = next(
        (c["hex"] for c in profile["palette"]["colors"] if c["role"] == "neutral"), "#1F1F1F"
    )
    primary = next(c["hex"] for c in profile["palette"]["colors"] if c["role"] == "primary")
    events: list[RunEventOut] = []
    logo_refs = {}
    if state.logo is not None and state.logo.rgba is not None:
        for name, data in logo_mod.variants(state.logo.rgba, dark).items():
            logo_refs[name] = await state.put_file(f"logo_{_file(name)}.png", data, "image/png")
    else:
        head = profile["typography"]["headline"]
        data = logo_mod.wordmark(profile["name"], head["family"], head["weight"], primary)
        logo_refs["wordmark"] = await state.put_file("wordmark.png", data, "image/png")
    edge = deps.catalogs.limit("previewLongEdge")
    base = max(state.products, key=lambda p: p.asset.quality.score if p.asset.quality else 0).image
    previews = {}
    for preset in profile["stylePresets"]:
        paper = colors.get(preset["lut"].get("paperColorKey", ""), {}).get("hex")
        previews[preset["presetId"]] = await state.put_file(
            f"preview_{preset['presetId']}.jpg",
            _preview(base, preset["lut"], paper, edge),
            "image/jpeg",
        )
    brand, _ = await brands.get_or_create(deps, state.ctx)
    active = None
    if brand.activeVersion is not None:
        active = await deps.repo.get_version(state.ctx, state.brand_id, brand.activeVersion)

    def change(draft) -> None:
        draft.files.logo.update(logo_refs)
        draft.files.previews = previews
        draft.basedOnVersion = brand.activeVersion
        state.mark(draft, "presets")
        logo_warn = any(w.section == "logo" for w in draft.warnings)
        state.mark(draft, "logo", "warning" if logo_warn else "ready")
        if active is not None:
            for section in changed_sections(draft.profile, active.profile):
                draft.sectionState[section].changedFromActive = True

    await state.save_draft(change)
    logo_codes = [w.code for w in state.draft.warnings if w.section == "logo"]
    if "wordmark" in logo_refs or logo_codes:
        events.append(state.section_event("logo", logo_codes or None))
    preset_codes = [w.code for w in state.draft.warnings if w.section == "presets"]
    events.append(state.section_event("presets", preset_codes or None))
    return events
