"""Grade pipeline per channel (T021, FR-014, FR-015, research R6).

Order on the photo layer after the final resize: 3D LUT (004 recipe compiled at 33 points,
cached per recipe hash), vignette, one restrained unsharp mask, then seeded luminance-only grain.
Sharpening never follows grain. Overlays are drawn afterwards and receive none of this.
"""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from typing import Any

import numpy as np
from PIL import Image, ImageFilter

from app.brand.lut import apply_lut, build_lut


def recipe_hash(recipe: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(recipe, sort_keys=True).encode()).hexdigest()[:16]


@lru_cache(maxsize=32)
def _lut(recipe_json: str, grid: int) -> np.ndarray:
    return build_lut(json.loads(recipe_json), size=grid)


def seed_for(*parts: str) -> int:
    return int.from_bytes(hashlib.sha256("|".join(parts).encode()).digest()[:8], "big")


def vignette(image: Image.Image, pct: float) -> Image.Image:
    if pct <= 0:
        return image
    w, h = image.size
    y, x = np.ogrid[:h, :w]
    dist = np.sqrt(((x - w / 2) / (w / 2)) ** 2 + ((y - h / 2) / (h / 2)) ** 2) / np.sqrt(2)
    factor = 1 - (pct / 100) * np.clip(dist, 0, 1) ** 2
    arr = np.asarray(image, dtype=np.float64) * factor[..., None]
    return Image.fromarray((arr + 0.5).clip(0, 255).astype(np.uint8), "RGB")


def grain(
    image: Image.Image, sigma: float, seed: int, *, shadow_boost: float, reference_width: int
) -> Image.Image:
    if sigma <= 0:
        return image
    arr = np.asarray(image, dtype=np.float64)
    sigma = sigma * image.size[0] / reference_width
    luma = arr @ np.array([0.2126, 0.7152, 0.0722])
    scale = 1 + (shadow_boost - 1) * (1 - luma / 255.0)
    noise = np.random.default_rng(seed).normal(0.0, sigma, arr.shape[:2]) * scale
    return Image.fromarray((arr + noise[..., None] + 0.5).clip(0, 255).astype(np.uint8), "RGB")


def grade(
    image: Image.Image,
    recipe: dict[str, Any] | None,
    *,
    seed: int,
    cfg: dict[str, Any],
    sharpen_factor: float = 1.0,
    grain_factor: float = 1.0,
    flat: bool = False,
) -> tuple[Image.Image, list[str]]:
    """Returns the graded photo layer and the lineage operations applied."""
    if not recipe:
        return image.convert("RGB"), []
    ops: list[str] = []
    out = apply_lut(image.convert("RGB"), _lut(json.dumps(recipe, sort_keys=True), cfg["lutGrid"]))
    ops.append("lut")
    flat = flat or bool(recipe.get("flat"))
    vig = float(recipe.get("vignettePct") or 0)
    if vig > 0 and not flat:
        out = vignette(out, min(vig, 15.0))
        ops.append("vignette")
    percent = int(min(80, float(recipe.get("sharpenPercent") or 0)) * sharpen_factor)
    if percent > 0:
        out = out.filter(
            ImageFilter.UnsharpMask(
                radius=cfg["sharpenRadius"], percent=percent, threshold=cfg["sharpenThreshold"]
            )
        )
        ops.append("sharpen")
    sigma = min(4.0, float(recipe.get("grainSigma") or 0)) * grain_factor
    if sigma > 0 and not flat:
        out = grain(
            out,
            sigma,
            seed,
            shadow_boost=cfg["grainShadowBoost"],
            reference_width=cfg["grainReferenceWidth"],
        )
        ops.append("grain")
    return out, ops


def saturation_pullback(image: Image.Image, factor: float) -> Image.Image:
    arr = np.asarray(image.convert("RGB"), dtype=np.float64)
    luma = (arr @ np.array([0.2126, 0.7152, 0.0722]))[..., None]
    out = luma + (arr - luma) * factor
    return Image.fromarray((out + 0.5).clip(0, 255).astype(np.uint8), "RGB")
