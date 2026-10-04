"""Logo cleanup in code (research R3, constitution VI: the logo is never regenerated nor sent to an
image model). Reuses the 003 rembg segmenter, checks quality, trims, pads and renders variants.
A logo that already carries real transparency keeps its own alpha (no segmentation), so open
marks such as a ring badge stay open instead of becoming a filled disc."""

from __future__ import annotations

import io
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from app.brand.color import hex_to_rgb
from app.core.config import SERVICE_ROOT

FONT_DIR = SERVICE_ROOT / "assets" / "fonts"


@dataclass
class LogoResult:
    rgba: Image.Image | None
    quality: dict[str, Any]
    tips: list[str] = field(default_factory=list)
    segmented: bool = True


def _largest_component_share(binary: np.ndarray) -> float:
    from scipy import ndimage

    labels, count = ndimage.label(binary)
    if count == 0:
        return 0.0
    sizes = np.bincount(labels.reshape(-1))[1:]
    return float(sizes.max() / sizes.sum())


def _skew_degrees(binary: np.ndarray) -> float:
    """Deviation of the principal axis from horizontal or vertical (0 when roughly isotropic)."""
    ys, xs = np.nonzero(binary)
    if len(xs) < 50:
        return 0.0
    coords = np.stack([xs - xs.mean(), ys - ys.mean()])
    cov = np.cov(coords)
    evals, evecs = np.linalg.eigh(cov)
    if evals[1] <= 0 or evals[0] / evals[1] > 0.6:
        return 0.0
    vx, vy = evecs[:, 1]
    angle = abs(math.degrees(math.atan2(vy, vx))) % 90
    return min(angle, 90 - angle)


def source_alpha(image: Image.Image, rules: dict[str, Any]) -> np.ndarray | None:
    """The image's own alpha when enough of it is transparent to be a deliberate cut-out."""
    if image.mode not in ("RGBA", "LA", "PA") and "transparency" not in image.info:
        return None
    alpha = np.asarray(image.convert("RGBA").getchannel("A"), dtype=np.uint8)
    threshold = int(rules.get("alphaThreshold", 128))
    if float((alpha < threshold).mean()) < float(rules.get("sourceAlphaMinTransparent", 0.02)):
        return None
    return alpha


async def clean(
    image: Image.Image,
    segmenter: Any,
    rules: dict[str, Any],
    *,
    screenshot: bool = False,
    clutter: bool = False,
) -> LogoResult:
    own_alpha = source_alpha(image, rules)
    rgb = image.convert("RGB")
    if own_alpha is not None:
        alpha = own_alpha
    else:
        mask = await segmenter.mask(rgb)
        alpha = np.asarray(mask.convert("L"), dtype=np.uint8)
    binary = alpha >= int(rules.get("alphaThreshold", 128))
    fg_ratio = float(binary.mean())
    tips: list[str] = []
    if binary.sum() == 0:
        quality = {
            "status": "needs_retake",
            "tipIds": ["brandkit.tip.logo_plain_background"],
            "shortEdgePx": 0,
            "foregroundRatio": 0.0,
        }
        return LogoResult(
            rgba=None, quality=quality, tips=quality["tipIds"], segmented=own_alpha is None
        )

    small = Image.fromarray((binary * 255).astype(np.uint8)).resize(
        (max(1, rgb.width // 4), max(1, rgb.height // 4)), Image.Resampling.NEAREST
    )
    small_bin = np.asarray(small) > 0
    dominant = _largest_component_share(small_bin)
    skew = _skew_degrees(small_bin)

    ys, xs = np.nonzero(binary)
    box = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    if own_alpha is not None:
        # Keep the logo's own anti-aliased edges and colours.
        rgba = image.convert("RGBA")
    else:
        rgba = rgb.copy()
        rgba.putalpha(Image.fromarray(np.where(binary, alpha, 0).astype(np.uint8)))
    trimmed = rgba.crop(box)
    short_edge = min(trimmed.size)

    if short_edge < int(rules.get("minShortEdgePx", 400)):
        tips.append("brandkit.tip.logo_closer")
    if not rules.get("foregroundMin", 0.05) <= fg_ratio <= rules.get("foregroundMax", 0.9):
        tips.append(
            "brandkit.tip.logo_closer" if fg_ratio < 0.05 else "brandkit.tip.logo_plain_background"
        )
    if skew > float(rules.get("maxSkewDegrees", 12)):
        tips.append("brandkit.tip.logo_front_light")
    if screenshot:
        tips.append("brandkit.tip.logo_no_screenshot")
    if clutter or dominant < float(rules.get("dominantComponentMin", 0.85)) * 0.5:
        tips.append("brandkit.tip.logo_plain_background")
    tips = list(dict.fromkeys(tips))[:5]

    pad = int(max(trimmed.size) * float(rules.get("padPct", 8)) / 100)
    side = max(trimmed.size) + 2 * pad
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(trimmed, ((side - trimmed.width) // 2, (side - trimmed.height) // 2), trimmed)
    quality = {
        "status": "needs_retake" if tips else "ok",
        "tipIds": tips,
        "shortEdgePx": int(short_edge),
        "foregroundRatio": round(fg_ratio, 4),
    }
    return LogoResult(rgba=square, quality=quality, tips=tips, segmented=own_alpha is None)


def _png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def _flat(alpha: Image.Image, rgb: tuple[int, int, int]) -> Image.Image:
    solid = Image.new("RGBA", alpha.size, (*rgb, 255))
    solid.putalpha(alpha)
    return solid


def variants(logo: Image.Image, dark_hex: str) -> dict[str, bytes]:
    """primary (transparent), on_dark (mark on the dark neutral), mono_white, mono_black."""
    alpha = logo.getchannel("A")
    on_dark = Image.new("RGBA", logo.size, (*hex_to_rgb(dark_hex), 255))
    on_dark.alpha_composite(logo)
    return {
        "primary": _png(logo),
        "onDark": _png(on_dark),
        "monoWhite": _png(_flat(alpha, (255, 255, 255))),
        "monoBlack": _png(_flat(alpha, (0, 0, 0))),
    }


def font_path(family: str, weight: int, fonts_catalog: dict[str, Any] | None = None) -> Path | None:
    """Bundled TTF for a family and weight (assets/fonts/fonts.yaml), nearest weight if missing."""
    catalog = fonts_catalog or _asset_fonts()
    for entry in catalog.get("families", []):
        if entry.get("family") != family:
            continue
        files = {int(k): v for k, v in (entry.get("files") or {}).items()}
        if not files:
            return None
        best = min(files, key=lambda w: abs(w - weight))
        ref = files[best]
        path = FONT_DIR / (ref["path"] if isinstance(ref, dict) else ref)
        return path if path.is_file() else None
    return None


def _asset_fonts() -> dict[str, Any]:
    import yaml

    path = FONT_DIR / "fonts.yaml"
    if not path.is_file():
        return {}
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def wordmark(text: str, family: str, weight: int, color_hex: str, size: int = 160) -> bytes:
    """Render the business name with a bundled font (no logo uploaded)."""
    path = font_path(family, weight)
    font: Any = ImageFont.truetype(str(path), size) if path else ImageFont.load_default(size=size)
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    left, top, right, bottom = probe.textbbox((0, 0), text, font=font)
    pad = size // 4
    img = Image.new("RGBA", (right - left + 2 * pad, bottom - top + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(img).text(
        (pad - left, pad - top), text, font=font, fill=(*hex_to_rgb(color_hex), 255)
    )
    return _png(img)
