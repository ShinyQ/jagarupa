"""Logo and halal mark placement (T025, FR-026 to FR-029, research R10).

The logo is the approved brand file (004 variant) chosen for the background, sized within the brand
range and never upscaled, stretched, rotated, recoloured or given effects; on busy backgrounds a
flat brand-colour plate goes behind it. The halal mark is the official platform file, unaltered,
placed only with a valid certificate on the composition date. No regulator logos are ever drawn.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from app.composer.contrast import hex_rgb, luminance, luminance_array

LIGHT_VARIANTS = ("primary", "monoBlack")
DARK_VARIANTS = ("onDark", "monoWhite")
VARIANT_NAMES = {
    "primary": "primary",
    "onDark": "on_dark",
    "monoWhite": "mono_white",
    "monoBlack": "mono_black",
    "wordmark": "wordmark",
}


@dataclass
class Placed:
    box: tuple[int, int, int, int]  # x0, y0, x1, y1
    variant: str | None = None
    width_px: int = 0
    plate: str | None = None
    finding: str | None = None


def region_stats(image: Image.Image, box: tuple[int, int, int, int]) -> tuple[float, float, float]:
    """(mean luminance 0..1, luminance std 0..255, Laplacian variance) of a region."""
    region = np.asarray(image.convert("RGB").crop(box), dtype=np.float64)
    if region.size == 0:
        return (1.0, 0.0, 0.0)
    lum = luminance_array(region)
    gray = region @ np.array([0.299, 0.587, 0.114])
    lap = (
        -4 * gray[1:-1, 1:-1] + gray[:-2, 1:-1] + gray[2:, 1:-1] + gray[1:-1, :-2] + gray[1:-1, 2:]
    )
    return (float(lum.mean()), float(gray.std()), float(lap.var()) if lap.size else 0.0)


def _align_x(align: str, x0: int, x1: int, width: int) -> int:
    if align == "end":
        return x1 - width
    if align == "center":
        return x0 + (x1 - x0 - width) // 2
    return x0


def place_logo(
    canvas: Image.Image,
    logos: dict[str, Image.Image],
    slot: tuple[int, int, int, int],
    align: str,
    *,
    width_pct: tuple[float, float],
    min_px: int,
    clear_pct: float,
    busy: dict[str, float],
    palette: list[str],
) -> Placed | None:
    if not logos:
        return None
    x0, y0, x1, y1 = slot
    mean, std, lap = region_stats(canvas, slot)
    order = LIGHT_VARIANTS if mean >= 0.45 else DARK_VARIANTS
    key = next((k for k in order if k in logos), None) or next(iter(logos))
    logo = logos[key].convert("RGBA")
    lw, lh = logo.size
    target = round(width_pct[0] / 100 * canvas.width)
    target = min(target, x1 - x0, round((y1 - y0) * lw / max(lh, 1)))
    finding = None
    if lw < min_px:
        finding = "CMP-LOGO-01"
    width = max(1, min(target, lw))
    height = max(1, round(lh * width / lw))
    logo = logo.resize((width, height), Image.Resampling.LANCZOS) if width != lw else logo
    x = _align_x(align, x0, x1, width)
    y = y0
    plate = None
    if std > busy["luminanceStd"] or lap > busy["laplacianVariance"]:
        pad = max(2, round(clear_pct / 100 * height))
        logo_lum = luminance_array(np.asarray(logo.convert("RGB"), dtype=np.float64))
        alpha = np.asarray(logo.getchannel("A"), dtype=np.float64) / 255.0
        mean_logo = float((logo_lum * alpha).sum() / max(alpha.sum(), 1.0))
        if palette:
            plate = max(palette, key=lambda c: abs(luminance(c) - mean_logo))
            ImageDraw.Draw(canvas).rectangle(
                (x - pad, y - pad, x + width + pad - 1, y + height + pad - 1), fill=hex_rgb(plate)
            )
    canvas.paste(logo, (x, y), logo)
    return Placed(
        (x, y, x + width, y + height), VARIANT_NAMES.get(key, "primary"), width, plate, finding
    )


def halal_valid(halal: dict[str, Any] | None, on: date) -> bool:
    if not halal or halal.get("status") not in ("valid", "expiring"):
        return False
    expires = halal.get("expiresAt")
    if not expires:
        return False
    try:
        return date.fromisoformat(str(expires)[:10]) >= on
    except ValueError:
        return False


def place_halal(
    canvas: Image.Image,
    mark: Image.Image,
    slot: tuple[int, int, int, int],
    align: str,
    *,
    min_short_px: int,
    width_pct: float,
) -> Placed:
    x0, y0, x1, _ = slot
    mark = mark.convert("RGBA")
    mw, mh = mark.size
    width = max(round(width_pct / 100 * canvas.width), round(min_short_px * mw / min(mw, mh)))
    height = round(mh * width / mw)
    if min(width, height) < min_short_px:
        scale = min_short_px / min(width, height)
        width, height = round(width * scale), round(height * scale)
    resized = mark.resize((width, height), Image.Resampling.LANCZOS)
    x = _align_x(align, x0, x1, width)
    canvas.paste(resized, (x, y0), resized)
    return Placed((x, y0, x + width, y0 + height), width_px=width)
