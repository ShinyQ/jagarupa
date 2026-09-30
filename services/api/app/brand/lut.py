"""LUT recipes (research R8, FR-020, FR-021): recipe -> 17 point 3D LUT, trilinear apply, then
luminance grain, vignette and a single unsharp mask. Deterministic; shared with the 006 Composer."""

from __future__ import annotations

from typing import Any

import numpy as np
from PIL import Image, ImageFilter

GRID = 17

# Base looks: (saturation multiplier, contrast, black lift, warmth) applied before the recipe.
_BASES: dict[str, tuple[float, float, float, float]] = {
    "warm_natural": (1.0, 1.02, 0.0, 0.02),
    "neutral_muted": (0.92, 0.98, 0.01, 0.0),
    "warm_lifted": (0.97, 0.95, 0.03, 0.03),
    "minimal": (1.0, 1.0, 0.0, 0.0),
    "brand_paper": (1.0, 1.0, 0.0, 0.0),
}


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _transform(rgb: np.ndarray, recipe: dict[str, Any]) -> np.ndarray:
    """rgb in 0..1, shape (..., 3)."""
    base_sat, base_con, base_lift, base_warm = _BASES.get(
        recipe.get("base", "minimal"), _BASES["minimal"]
    )
    out = rgb.copy()
    warm = base_warm + float(recipe.get("temperatureK", 0)) / 800 * 0.08
    tint = float(recipe.get("tint", 0)) / 20 * 0.04
    out[..., 0] *= 1 + warm
    out[..., 2] *= 1 - warm
    out[..., 1] *= 1 - tint
    luma = 0.2126 * out[..., 0] + 0.7152 * out[..., 1] + 0.0722 * out[..., 2]
    sat = base_sat * float(recipe.get("saturation", 1.0))
    out = luma[..., None] + (out - luma[..., None]) * sat
    contrast = base_con * float(recipe.get("contrast", 1.0))
    out = (out - 0.5) * contrast + 0.5
    lift = base_lift + float(recipe.get("blackLift", 0.0))
    out = out * (1 - lift) + lift
    return np.clip(out, 0.0, 1.0)


def build_lut(recipe: dict[str, Any], size: int = GRID) -> np.ndarray:
    axis = np.linspace(0.0, 1.0, size)
    r, g, b = np.meshgrid(axis, axis, axis, indexing="ij")
    return _transform(np.stack([r, g, b], axis=-1), recipe)


def apply_lut(image: Image.Image, lut: np.ndarray) -> Image.Image:
    size = lut.shape[0]
    arr = np.asarray(image.convert("RGB"), dtype=np.float64) / 255.0 * (size - 1)
    i0 = np.floor(arr).astype(np.int64).clip(0, size - 2)
    f = arr - i0
    r0, g0, b0 = i0[..., 0], i0[..., 1], i0[..., 2]
    fr, fg, fb = f[..., 0:1], f[..., 1:2], f[..., 2:3]
    out = np.zeros(arr.shape, dtype=np.float64)
    for dr in (0, 1):
        wr = fr if dr else 1 - fr
        for dg in (0, 1):
            wg = fg if dg else 1 - fg
            for db in (0, 1):
                wb = fb if db else 1 - fb
                out += wr * wg * wb * lut[r0 + dr, g0 + dg, b0 + db]
    return Image.fromarray((out * 255.0 + 0.5).clip(0, 255).astype(np.uint8), "RGB")


def _grain(image: Image.Image, sigma: float, seed: int) -> Image.Image:
    if sigma <= 0:
        return image
    arr = np.asarray(image, dtype=np.float64)
    noise = np.random.default_rng(seed).normal(0.0, sigma, arr.shape[:2])
    return Image.fromarray((arr + noise[..., None]).clip(0, 255).astype(np.uint8), "RGB")


def _vignette(image: Image.Image, pct: float) -> Image.Image:
    if pct <= 0:
        return image
    w, h = image.size
    y, x = np.ogrid[:h, :w]
    dist = np.sqrt(((x - w / 2) / (w / 2)) ** 2 + ((y - h / 2) / (h / 2)) ** 2) / np.sqrt(2)
    factor = 1 - (pct / 100) * np.clip(dist, 0, 1) ** 2
    arr = np.asarray(image, dtype=np.float64) * factor[..., None]
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGB")


def apply(image: Image.Image, recipe: dict[str, Any], *, seed: int = 0) -> Image.Image:
    """Grade an image with a LUT recipe (brand-kit-version.v1 stylePresets.lut)."""
    graded = apply_lut(image, build_lut(recipe))
    graded = _grain(graded, _clamp(float(recipe.get("grainSigma", 0)), 0, 4), seed)
    graded = _vignette(graded, _clamp(float(recipe.get("vignettePct", 0)), 0, 15))
    percent = int(_clamp(float(recipe.get("sharpenPercent", 0)), 0, 80))
    if percent:
        graded = graded.filter(ImageFilter.UnsharpMask(radius=1.2, percent=percent, threshold=2))
    return graded
