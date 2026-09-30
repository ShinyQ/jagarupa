"""Step `kit_synthesizer` (T031): the second and last logical model call (Luna, xhigh) with strict
`kit-synthesis.v1` output. Inputs: swatch strip, logo, the 2 best product photos, the photo
analysis and the answers; the system prompt is a stable, cacheable prefix of catalogs and rules."""

from __future__ import annotations

import copy
from typing import Any

from app.brand import ai, prompting
from app.brand.pipeline.state import KitFailure, KitState, jpeg_bytes


def coerce(data: dict[str, Any]) -> dict[str, Any]:
    """Trim strings and lists the model may overrun; enums and structure stay strict."""
    out = copy.deepcopy(data)

    def trim(obj: Any, limit: int) -> None:
        if isinstance(obj, dict):
            for lang in ("id", "en"):
                if isinstance(obj.get(lang), str):
                    obj[lang] = obj[lang].replace("\u2014", ", ")[:limit]

    trim(out.get("tagline"), 60)
    for item in out.get("do", []) + out.get("dont", []):
        trim(item, 120)
    tone = out.get("tone", {})
    for item in tone.get("principles", []):
        trim(item, 40)
    for item in tone.get("samples", []):
        trim(item, 400)
    photo = out.get("photography", {})
    for key in ("lighting", "angle", "grade"):
        trim(photo.get(key), 120)
    for key, limit in (("backgrounds", 60), ("props", 60), ("sceneLibrary", 200)):
        for item in photo.get(key, []):
            trim(item, limit)
    if isinstance(photo.get("backgrounds"), list):
        photo["backgrounds"] = photo["backgrounds"][:6]
    if isinstance(photo.get("props"), list):
        photo["props"] = photo["props"][:8]
    for color in out.get("colors", []):
        for key in ("nameId", "nameEn"):
            if isinstance(color.get(key), str):
                color[key] = color[key][:40]
    if isinstance(out.get("colors"), list):
        out["colors"] = out["colors"][:8]
    for preset in out.get("presets", []):
        if isinstance(preset.get("temperatureDelta"), int | float):
            preset["temperatureDelta"] = int(max(-300, min(300, preset["temperatureDelta"])))
        if isinstance(preset.get("saturationDelta"), int | float):
            preset["saturationDelta"] = max(-0.15, min(0.05, float(preset["saturationDelta"])))
        if isinstance(preset.get("grainDelta"), int | float):
            preset["grainDelta"] = max(-1.0, min(1.0, float(preset["grainDelta"])))
    return out


async def run(state: KitState) -> None:
    deps = state.deps
    assert state.palette is not None and state.analysis is not None
    analysis = state.analysis.data
    answers = state.data.answers.model_dump(exclude_none=True) if state.data.answers else {}
    lettering = (
        (analysis.get("logo") or {}).get("lettering", "none") if analysis.get("logo") else "none"
    )
    content: list[dict[str, Any]] = [
        ai.text_part(
            prompting.synthesizer_user_text(
                business_name=state.business_name,
                answers=answers,
                analysis=analysis,
                candidates=state.palette.candidates,
                derived=state.palette.derived,
                lettering=lettering,
                no_logo=state.logo_image is None,
            )
        ),
        ai.png_part(state.palette.swatch_png, "high"),
    ]
    if state.logo_image is not None:
        content.append(
            ai.image_part(
                jpeg_bytes(state.logo_image, deps.catalogs.limit("modelLongEdge")), "high"
            )
        )
    best = sorted(state.products, key=lambda p: -(p.asset.quality.score if p.asset.quality else 0))[
        :2
    ]
    content += [ai.image_part(p.jpeg, "low") for p in best]
    try:
        result = await deps.model.structured(
            "kit-synthesis.v1",
            prompting.synthesizer_system(deps.catalogs),
            content,
            user=state.ctx.user_id,
            validate=ai.checker("kit-synthesis.v1", coerce),
        )
    except ai.ModelFailed as exc:
        state.usage.add(exc.usage)
        raise KitFailure("BRANDKIT_SYNTHESIS_FAILED") from exc
    state.usage.add(result.usage)
    state.synthesis = result
