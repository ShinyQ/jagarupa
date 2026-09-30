"""Real photo processing for food delivery packs (T053, FR-012, research R4).

Only orientation, straighten, crop, exposure, white balance and resize are applied to the seller's
real library photo: no generation, background replacement, inpainting, LUT, grain or vignette.
"""

from __future__ import annotations

import io
import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from PIL import Image, ImageOps

from app.composer import crop as crop_mod
from app.composer.contrast import luminance_array


@dataclass
class RealPhoto:
    image: Image.Image | None
    operations: list[str] = field(default_factory=list)
    missing_reason: str | None = None
    product_box: list[float] | None = None
    retake_tip: str | None = None


def _l_star(y: np.ndarray) -> np.ndarray:
    f = np.where(y > 0.008856, np.cbrt(y), 7.787 * y + 16 / 116)
    return 116 * f - 16


def mean_l(image: Image.Image) -> float:
    return float(_l_star(luminance_array(np.asarray(image.convert("RGB")))).mean())


def clipped_pct(image: Image.Image) -> float:
    arr = np.asarray(image.convert("RGB"))
    return float((arr.max(axis=2) >= 250).mean() * 100)


def straighten_angle(image: Image.Image, max_deg: float) -> float:
    """Dominant near-horizontal line angle (OpenCV Hough) when available; 0 otherwise."""
    try:
        import cv2
    except ImportError:  # pragma: no cover - opencv is an api dependency
        return 0.0
    gray = np.asarray(image.convert("L").resize((512, max(1, 512 * image.height // image.width))))
    edges = cv2.Canny(gray, 60, 160)
    lines = cv2.HoughLinesP(edges, 1, np.pi / 360, 80, minLineLength=120, maxLineGap=8)
    if lines is None:
        return 0.0
    angles = []
    for x1, y1, x2, y2 in np.asarray(lines).reshape(-1, 4):
        deg = math.degrees(math.atan2(y2 - y1, x2 - x1))
        if abs(deg) <= max_deg:
            angles.append(deg)
    if len(angles) < 3:
        return 0.0
    return float(np.median(angles))


def gray_world(image: Image.Image) -> Image.Image:
    arr = np.asarray(image.convert("RGB"), dtype=np.float64)
    means = arr.reshape(-1, 3).mean(axis=0)
    gains = np.clip(means.mean() / np.maximum(means, 1), 0.85, 1.15)
    return Image.fromarray((arr * gains + 0.5).clip(0, 255).astype(np.uint8), "RGB")


def expose(image: Image.Image, target_l: float, max_clipped: float) -> tuple[Image.Image, float]:
    arr = np.asarray(image.convert("RGB"), dtype=np.float64)
    current = mean_l(image)
    gain = float(np.clip((target_l + 16) / max(current + 16, 1), 0.8, 1.35))
    while gain > 1.0:
        out = (arr * gain).clip(0, 255)
        if float((out.max(axis=2) >= 250).mean() * 100) <= max_clipped:
            break
        gain -= 0.02
    out = (arr * gain + 0.5).clip(0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGB"), round(gain, 3)


def process(
    data: bytes,
    size: tuple[int, int],
    *,
    subject_box: tuple[float, float, float, float] | None,
    cfg: dict[str, Any],
    max_upscale: float,
) -> RealPhoto:
    ops: list[str] = []
    with Image.open(io.BytesIO(data)) as raw:
        orientation = raw.getexif().get(0x0112, 1)
        oriented = ImageOps.exif_transpose(raw) if orientation != 1 else raw
        if orientation != 1:
            ops.append("orient")
        image = oriented.convert("RGB")
    angle = straighten_angle(image, float(cfg["maxStraightenDeg"]))
    if abs(angle) >= 0.3:
        w, h = image.size
        rotated = image.rotate(angle, resample=Image.Resampling.BICUBIC, expand=False)
        rad = math.radians(abs(angle))
        # Largest axis-aligned rectangle inside the rotated frame: no invented corners.
        cw = int(w * math.cos(rad) - h * math.sin(rad))
        ch = int(h * math.cos(rad) - w * math.sin(rad))
        if cw > 0 and ch > 0:
            image = rotated.crop(((w - cw) // 2, (h - ch) // 2, (w + cw) // 2, (h + ch) // 2))
            ops.append("straighten")
    plan = crop_mod.plan(image.size, size, subject_box, max_upscale=max_upscale, margin_pct=2)
    if plan is None:
        tip = "channels.retake.source_too_small"
        return RealPhoto(None, ops, "source_too_small", retake_tip=tip)
    ops.append("crop")
    src_size = image.size
    image = image.crop(plan.box)
    image = gray_world(image)
    ops.append("white_balance")
    image, gain = expose(image, float(cfg["targetMeanL"]), float(cfg["maxClippedPct"]))
    if gain != 1.0:
        ops.append("exposure")
    if image.size != size:
        image = image.resize(size, Image.Resampling.LANCZOS)
        ops.append("resize")
    box = crop_mod.map_box(subject_box, src_size, plan) if subject_box else None
    tip = None
    if box and (box[0] <= 0.0 or box[1] <= 0.0 or box[0] + box[2] >= 1.0 or box[1] + box[3] >= 1.0):
        tip = "channels.retake.dish_cropped"
    return RealPhoto(image, ops, None, box, tip)
