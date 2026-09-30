"""Crop planner (T020, FR-010, FR-013, research R4).

The largest crop at the pack ratio inside the master, slid from the centre toward the product box
(plus a margin) so the product stays whole; then a Lanczos resize to the exact pack size. The source
is never upscaled by more than `maxUpscale`, never padded, stretched or outpainted.
"""

from __future__ import annotations

from dataclasses import dataclass

from PIL import Image


@dataclass
class CropPlan:
    box: tuple[int, int, int, int]  # x0, y0, x1, y1 in source pixels
    scale: float  # output width / crop width


def plan(
    src_size: tuple[int, int],
    out_size: tuple[int, int],
    product_box: tuple[float, float, float, float] | None,
    *,
    max_upscale: float,
    margin_pct: float = 4.0,
) -> CropPlan | None:
    """`product_box` is normalized (x, y, w, h). None when no crop fits the upscale cap."""
    sw, sh = src_size
    ow, oh = out_size
    target = ow / oh
    if sw / sh > target:
        ch = sh
        cw = min(sw, round(ch * target))
    else:
        cw = sw
        ch = min(sh, round(cw / target))
    scale = ow / cw
    if scale > max_upscale + 1e-6:
        return None
    x0 = (sw - cw) / 2
    y0 = (sh - ch) / 2
    if product_box is not None:
        m = margin_pct / 100
        px0 = (product_box[0] - m) * sw
        py0 = (product_box[1] - m) * sh
        px1 = (product_box[0] + product_box[2] + m) * sw
        py1 = (product_box[1] + product_box[3] + m) * sh
        if px1 > x0 + cw:
            x0 = px1 - cw
        if px0 < x0:
            x0 = px0
        if py1 > y0 + ch:
            y0 = py1 - ch
        if py0 < y0:
            y0 = py0
    x0 = int(round(min(max(0, x0), sw - cw)))
    y0 = int(round(min(max(0, y0), sh - ch)))
    return CropPlan((x0, y0, x0 + cw, y0 + ch), scale)


def apply(image: Image.Image, crop: CropPlan, out_size: tuple[int, int]) -> Image.Image:
    region = image.crop(crop.box)
    if region.size == out_size:
        return region.copy()
    return region.resize(out_size, Image.Resampling.LANCZOS)


def map_box(
    box: tuple[float, float, float, float] | None,
    src_size: tuple[int, int],
    crop: CropPlan,
) -> list[float] | None:
    """Normalized source box to normalized output box (clipped to the canvas)."""
    if box is None:
        return None
    sw, sh = src_size
    x0, y0, x1, y1 = crop.box
    cw, ch = x1 - x0, y1 - y0
    bx0 = (box[0] * sw - x0) / cw
    by0 = (box[1] * sh - y0) / ch
    bx1 = ((box[0] + box[2]) * sw - x0) / cw
    by1 = ((box[1] + box[3]) * sh - y0) / ch
    bx0, by0 = max(0.0, bx0), max(0.0, by0)
    bx1, by1 = min(1.0, bx1), min(1.0, by1)
    if bx1 <= bx0 or by1 <= by0:
        return None
    return [round(bx0, 4), round(by0, 4), round(bx1 - bx0, 4), round(by1 - by0, 4)]
