"""Color math shared by the brand kit (004) and the Guardian and Composer (006): sRGB to CIELAB
(D65), CIEDE2000 (Sharma, Wu and Dalal 2005) and WCAG 2.x luminance and contrast. numpy only."""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np

Lab = tuple[float, float, float]

_D65 = np.array([0.95047, 1.0, 1.08883])
_M_RGB_XYZ = np.array(
    [
        [0.4124564, 0.3575761, 0.1804375],
        [0.2126729, 0.7151522, 0.0721750],
        [0.0193339, 0.1191920, 0.9503041],
    ]
)
_M_XYZ_RGB = np.linalg.inv(_M_RGB_XYZ)


# Hex helpers ---------------------------------------------------------------------------------


def normalize_hex(value: str) -> str:
    text = value.strip().lstrip("#")
    if len(text) != 6 or any(ch not in "0123456789abcdefABCDEF" for ch in text):
        raise ValueError(f"invalid hex color {value!r}")
    return "#" + text.upper()


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    text = normalize_hex(value)[1:]
    return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)


def rgb_to_hex(rgb: Sequence[float]) -> str:
    r, g, b = (int(round(max(0.0, min(255.0, float(c))))) for c in rgb[:3])
    return f"#{r:02X}{g:02X}{b:02X}"


# sRGB <-> Lab --------------------------------------------------------------------------------


def srgb_to_linear(values: np.ndarray) -> np.ndarray:
    c = np.asarray(values, dtype=np.float64) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(values: np.ndarray) -> np.ndarray:
    c = np.clip(np.asarray(values, dtype=np.float64), 0.0, 1.0)
    out = np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(c, 1 / 2.4) - 0.055)
    return out * 255.0


def rgb_array_to_lab(rgb: np.ndarray) -> np.ndarray:
    """(..., 3) uint8/float sRGB to (..., 3) CIELAB D65."""
    xyz = srgb_to_linear(rgb) @ _M_RGB_XYZ.T / _D65
    eps, kappa = 216 / 24389, 24389 / 27
    f = np.where(xyz > eps, np.cbrt(xyz), (kappa * xyz + 16) / 116)
    lab = np.empty_like(f)
    lab[..., 0] = 116 * f[..., 1] - 16
    lab[..., 1] = 500 * (f[..., 0] - f[..., 1])
    lab[..., 2] = 200 * (f[..., 1] - f[..., 2])
    return lab


def lab_array_to_rgb(lab: np.ndarray) -> np.ndarray:
    lab = np.asarray(lab, dtype=np.float64)
    fy = (lab[..., 0] + 16) / 116
    fx = fy + lab[..., 1] / 500
    fz = fy - lab[..., 2] / 200
    eps, kappa = 216 / 24389, 24389 / 27

    def inv(t: np.ndarray) -> np.ndarray:
        t3 = t**3
        return np.where(t3 > eps, t3, (116 * t - 16) / kappa)

    xyz = np.stack(
        [inv(fx), np.where(lab[..., 0] > kappa * eps, fy**3, lab[..., 0] / kappa), inv(fz)], -1
    )
    linear = (xyz * _D65) @ _M_XYZ_RGB.T
    return linear_to_srgb(linear)


def hex_to_lab(value: str) -> Lab:
    lab = rgb_array_to_lab(np.array(hex_to_rgb(value), dtype=np.float64))
    return float(lab[0]), float(lab[1]), float(lab[2])


def lab_to_hex(lab: Sequence[float]) -> str:
    return rgb_to_hex(lab_array_to_rgb(np.array(lab[:3], dtype=np.float64)))


def lch_to_lab(lightness: float, chroma: float, hue_deg: float) -> Lab:
    h = math.radians(hue_deg)
    return lightness, chroma * math.cos(h), chroma * math.sin(h)


def lab_to_lch(lab: Sequence[float]) -> tuple[float, float, float]:
    chroma = math.hypot(lab[1], lab[2])
    hue = math.degrees(math.atan2(lab[2], lab[1])) % 360
    return float(lab[0]), chroma, hue


# CIEDE2000 -----------------------------------------------------------------------------------


def ciede2000(lab1: Sequence[float], lab2: Sequence[float]) -> float:
    """CIEDE2000 color difference (kL = kC = kH = 1), Sharma 2005 reference formulation."""
    l1, a1, b1 = (float(v) for v in lab1[:3])
    l2, a2, b2 = (float(v) for v in lab2[:3])
    c1, c2 = math.hypot(a1, b1), math.hypot(a2, b2)
    c_bar = (c1 + c2) / 2
    g = 0.5 * (1 - math.sqrt(c_bar**7 / (c_bar**7 + 25**7)))
    a1p, a2p = (1 + g) * a1, (1 + g) * a2
    c1p, c2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360 if (a1p or b1) else 0.0
    h2p = math.degrees(math.atan2(b2, a2p)) % 360 if (a2p or b2) else 0.0

    dlp = l2 - l1
    dcp = c2p - c1p
    if c1p * c2p == 0:
        dhp = 0.0
    else:
        diff = h2p - h1p
        if diff > 180:
            diff -= 360
        elif diff < -180:
            diff += 360
        dhp = diff
    dhp_big = 2 * math.sqrt(c1p * c2p) * math.sin(math.radians(dhp / 2))

    lp_bar = (l1 + l2) / 2
    cp_bar = (c1p + c2p) / 2
    if c1p * c2p == 0:
        hp_bar = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hp_bar = (h1p + h2p) / 2
    elif h1p + h2p < 360:
        hp_bar = (h1p + h2p + 360) / 2
    else:
        hp_bar = (h1p + h2p - 360) / 2

    t = (
        1
        - 0.17 * math.cos(math.radians(hp_bar - 30))
        + 0.24 * math.cos(math.radians(2 * hp_bar))
        + 0.32 * math.cos(math.radians(3 * hp_bar + 6))
        - 0.20 * math.cos(math.radians(4 * hp_bar - 63))
    )
    d_theta = 30 * math.exp(-(((hp_bar - 275) / 25) ** 2))
    rc = 2 * math.sqrt(cp_bar**7 / (cp_bar**7 + 25**7))
    sl = 1 + (0.015 * (lp_bar - 50) ** 2) / math.sqrt(20 + (lp_bar - 50) ** 2)
    sc = 1 + 0.045 * cp_bar
    sh = 1 + 0.015 * cp_bar * t
    rt = -math.sin(math.radians(2 * d_theta)) * rc
    return math.sqrt(
        (dlp / sl) ** 2 + (dcp / sc) ** 2 + (dhp_big / sh) ** 2 + rt * (dcp / sc) * (dhp_big / sh)
    )


def delta_e_hex(hex1: str, hex2: str) -> float:
    return ciede2000(hex_to_lab(hex1), hex_to_lab(hex2))


# WCAG ----------------------------------------------------------------------------------------


def relative_luminance(value: str) -> float:
    r, g, b = srgb_to_linear(np.array(hex_to_rgb(value), dtype=np.float64))
    return float(0.2126 * r + 0.7152 * g + 0.0722 * b)


def wcag_contrast(hex1: str, hex2: str) -> float:
    l1, l2 = relative_luminance(hex1), relative_luminance(hex2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)
