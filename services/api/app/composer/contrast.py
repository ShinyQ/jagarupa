"""WCAG contrast on real pixels (T023, FR-023, research R9).

Text colour luminance against the 5th and 95th percentile luminance of the rendered background
under the (dilated) text box; the worst ratio is the measured one. Remediation order: approved
palette pair, then a flat plate from the palette, then the footer strip (layout decides).
"""

from __future__ import annotations

import numpy as np
from PIL import Image


def hex_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


def rgb_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def _linear(channel: np.ndarray) -> np.ndarray:
    c = channel / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def luminance_array(rgb: np.ndarray) -> np.ndarray:
    lin = _linear(rgb.astype(np.float64))
    return 0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]


def luminance(color: str | tuple[int, int, int]) -> float:
    rgb = hex_rgb(color) if isinstance(color, str) else color
    return float(luminance_array(np.array(rgb, dtype=np.float64)))


def ratio(l1: float, l2: float) -> float:
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def pair_ratio(a: str, b: str) -> float:
    return ratio(luminance(a), luminance(b))


def background_band(
    image: Image.Image, box: tuple[int, int, int, int], *, dilate: int = 4, percentile: float = 5
) -> tuple[float, float]:
    """(low, high) luminance percentiles of the photo under `box` (x0, y0, x1, y1) dilated."""
    x0, y0, x1, y1 = box
    w, h = image.size
    x0, y0 = max(0, x0 - dilate), max(0, y0 - dilate)
    x1, y1 = min(w, x1 + dilate), min(h, y1 + dilate)
    if x1 <= x0 or y1 <= y0:
        return (0.0, 1.0)
    region = np.asarray(image.convert("RGB").crop((x0, y0, x1, y1)))
    lum = luminance_array(region)
    return (float(np.percentile(lum, percentile)), float(np.percentile(lum, 100 - percentile)))


def worst_ratio(text: str, band: tuple[float, float]) -> float:
    lt = luminance(text)
    return min(ratio(lt, band[0]), ratio(lt, band[1]))


def best_text_color(candidates: list[str], band: tuple[float, float]) -> tuple[str, float]:
    scored = [(worst_ratio(c, band), c) for c in candidates]
    scored.sort(key=lambda s: (-s[0], s[1]))
    return scored[0][1], round(scored[0][0], 2)
