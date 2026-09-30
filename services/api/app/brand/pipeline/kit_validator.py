"""Step `kit_validator` (T032): compose the profile in code, enforce the kit rules, instantiate the
UMKM rubric and rules pack refs, write the draft and mark the text sections ready."""

from __future__ import annotations

from app.brand import schemas, validator
from app.brand.models import ModelUse, Warning_
from app.brand.pipeline.state import KitFailure, KitState, RunEventOut
from app.brand.rubric import gate_ids_known, instantiate_rubric, rules_packs, weights_ok
from app.core.ids import iso

TEXT_SECTIONS = ("palette", "typography", "tone", "photography", "do_dont", "rubric")


def _products(state: KitState) -> list[dict]:
    out, seen = [], set()
    for p in state.products:
        sku = p.asset.skuClusterId
        if not sku or sku in seen:
            continue
        seen.add(sku)
        out.append(
            {
                "skuClusterId": sku,
                "coverAssetId": p.asset.id,
                "name": (p.asset.productName or "")[:80],
            }
        )
    return out


async def run(state: KitState) -> list[RunEventOut]:
    deps = state.deps
    assert state.synthesis is not None and state.analysis is not None and state.palette is not None
    analysis = state.analysis.data
    if state.logo is not None and state.logo_asset is not None:
        logo = {
            "source": "upload",
            "assetId": state.logo_asset.id,
            "quality": state.logo.quality,
            "lettering": (analysis.get("logo") or {}).get("lettering", "none")
            if analysis.get("logo")
            else "none",
        }
        logo_info = analysis.get("logo") or {}
        if (
            logo_info.get("isScreenshot")
            and "brandkit.tip.logo_no_screenshot" not in logo["quality"]["tipIds"]
        ):
            logo["quality"] = {
                **logo["quality"],
                "status": "needs_retake",
                "tipIds": [*logo["quality"]["tipIds"], "brandkit.tip.logo_no_screenshot"][:5],
            }
    else:
        logo = {
            "source": "wordmark",
            "assetId": None,
            "quality": {"status": "not_applicable", "tipIds": []},
            "lettering": "none",
        }
    answers = state.data.answers.model_dump(exclude_none=True) if state.data.answers else {}
    try:
        composed = validator.compose(
            synthesis=state.synthesis.data,
            analysis=analysis,
            palette=state.palette,
            logo=logo,
            answers=answers,
            business_name=state.business_name,
            products=_products(state),
            catalogs=deps.catalogs,
        )
    except validator.ValidationFailed as exc:
        raise KitFailure("BRANDKIT_VALIDATION_FAILED") from exc
    brand, _ = await _brand(state)
    rubric = instantiate_rubric(
        composed.profile,
        deps.catalogs,
        brand_id=state.brand_id,
        version=brand.latestVersion + 1,
        effective_date=iso()[:10],
    )
    packs = rules_packs(composed.profile, deps.catalogs)
    if (
        not weights_ok(rubric)
        or gate_ids_known(rubric, deps.catalogs)
        or schemas.errors("rubric.v1", rubric)
    ):
        raise KitFailure("BRANDKIT_VALIDATION_FAILED")
    state.composed = composed
    by_section: dict[str, list[str]] = {}
    for w in composed.warnings:
        by_section.setdefault(w["section"], []).append(w["code"])

    def change(draft) -> None:
        draft.profile = composed.profile
        draft.rubric = rubric
        draft.rulesPacks = packs
        draft.fontPairings = composed.font_pairings
        draft.selectedPairing = composed.selected_pairing
        draft.warnings = [Warning_.model_validate(w) for w in composed.warnings]
        draft.meta.catalogVersions = deps.catalogs.versions()
        draft.meta.templateVersion = deps.catalogs.rubric_template["version"]
        draft.meta.models = {
            "photoAnalyst": ModelUse.model_validate(state.analysis.meta()),
            "synthesizer": ModelUse.model_validate(state.synthesis.meta()),
        }
        for section in TEXT_SECTIONS:
            state.mark(draft, section, "warning" if by_section.get(section) else "ready")
        if logo["source"] == "wordmark" or by_section.get("logo"):
            state.mark(draft, "logo", "pending" if logo["source"] == "wordmark" else "warning")
        draft.sectionState["presets"].status = "pending"

    await state.save_draft(change)
    return [state.section_event(s, by_section.get(s)) for s in TEXT_SECTIONS]


async def _brand(state: KitState):
    from app.brand import brands

    return await brands.get_or_create(state.deps, state.ctx)
