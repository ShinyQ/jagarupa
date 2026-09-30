"""Step `photo_analyst` (T030): one `chat` call (Luna, xhigh) with strict `photo-analysis.v1`
output; fallback and repair live in `app.brand.ai`. A prohibited product blocks the run (G5)."""

from __future__ import annotations

import copy
from typing import Any

from app.brand import ai, prompting
from app.brand.pipeline.state import KitFailure, KitState, RunEventOut, jpeg_bytes


def coerce(data: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(data)
    photos = out.get("photos")
    if isinstance(photos, list):
        out["photos"] = photos[:10]
        for photo in out["photos"]:
            if isinstance(photo, dict):
                photo["props"] = [p[:40] for p in photo.get("props", []) if isinstance(p, str)][:6]
                photo["issues"] = list(dict.fromkeys(photo.get("issues", [])))[:5]
                for key, limit in (("background", 60), ("labelText", 120)):
                    if isinstance(photo.get(key), str):
                        photo[key] = photo[key][:limit]
    if isinstance(out.get("categoryConfidence"), int | float):
        out["categoryConfidence"] = max(0.0, min(1.0, float(out["categoryConfidence"])))
    return out


async def run(state: KitState) -> list[RunEventOut]:
    deps = state.deps
    content: list[dict[str, Any]] = [
        ai.text_part(prompting.analyst_user_text(len(state.products), state.logo_image is not None))
    ]
    if state.logo_image is not None:
        content.append(
            ai.image_part(
                jpeg_bytes(state.logo_image, deps.catalogs.limit("modelLongEdge")), "high"
            )
        )
    content += [ai.image_part(p.jpeg, "low") for p in state.products]
    try:
        result = await deps.model.structured(
            "photo-analysis.v1",
            prompting.photo_analyst_system(),
            content,
            user=state.ctx.user_id,
            validate=ai.checker("photo-analysis.v1", coerce),
        )
    except ai.ModelFailed as exc:
        state.usage.add(exc.usage)
        raise KitFailure("BRANDKIT_SYNTHESIS_FAILED") from exc
    state.usage.add(result.usage)
    state.analysis = result
    prohibited = result.data.get("prohibitedProduct", "none")
    if prohibited != "none":
        state.failure = KitFailure("INPUT_BLOCKED", blocked=True, category=prohibited)
        return [
            RunEventOut(
                "guardrail.blocked",
                {"stage": "G5", "reasonCode": "category_prohibited", "category": prohibited},
            )
        ]
    return []
