"""Size planning and fitting (FR-024 to FR-027, research R5).

`plan()` picks the request size an engine accepts for a target; `fit()` turns the delivered image
into the exact target by covering scale plus center crop (LANCZOS). Upscaling above 15% is flagged
`soft` on the generation record.
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from app.images.capabilities import ImageCapabilities, Size, SizePlan

if TYPE_CHECKING:
    from PIL.Image import Image


def _up16(value: float) -> int:
    return int(math.ceil(value / 16.0)) * 16


def _down16(value: float) -> int:
    return max(16, int(math.floor(value / 16.0)) * 16)


CROP_ONLY_MAX_EXCESS = 16  # below one multiple-of-16 step: center crop without resampling


def _cover(request: Size, target: Size) -> SizePlan:
    excess_w, excess_h = request.width - target.width, request.height - target.height
    if 0 <= excess_w < CROP_ONLY_MAX_EXCESS and 0 <= excess_h < CROP_ONLY_MAX_EXCESS:
        method = "none" if excess_w == excess_h == 0 else "crop"
        return SizePlan(request=request, target=target, method=method, upscale_pct=0.0)
    scale = max(target.width / request.width, target.height / request.height)
    same_aspect = request.width * target.height == request.height * target.width
    if request.width == target.width and request.height == target.height:
        method = "none"
    elif math.isclose(scale, 1.0, rel_tol=1e-9):
        method = "crop"
    elif same_aspect:
        method = "scale"
    else:
        method = "crop_scale"
    upscale = max(0.0, (scale - 1.0) * 100.0)
    return SizePlan(request=request, target=target, method=method, upscale_pct=round(upscale, 2))


def _multiple_of_16(caps: ImageCapabilities, target: Size, gen_request: Size | None) -> Size:
    if gen_request is not None:
        w, h = _up16(gen_request.width), _up16(gen_request.height)
    else:
        w, h = _up16(target.width), _up16(target.height)
    if caps.min_pixels and w * h < caps.min_pixels:
        factor = math.sqrt(caps.min_pixels / (w * h))
        w, h = _up16(w * factor), _up16(h * factor)
    long_edge, short_edge = max(w, h), min(w, h)
    if long_edge / short_edge > caps.max_aspect:
        short_edge = _up16(long_edge / caps.max_aspect)
        w, h = (long_edge, short_edge) if w >= h else (short_edge, long_edge)
    factor = 1.0
    if w * h > caps.max_pixels:
        factor = min(factor, math.sqrt(caps.max_pixels / (w * h)))
    if max(w, h) > caps.max_long_edge:
        factor = min(factor, caps.max_long_edge / max(w, h))
    if factor < 1.0:
        w, h = _down16(w * factor), _down16(h * factor)
    return Size(width=w, height=h)


def _fixed(caps: ImageCapabilities, target: Size) -> Size:
    if not caps.fixed_sizes:
        raise ValueError(f"{caps.engine_id}: fixed size mode without fixed sizes")
    aspect = target.width / target.height
    return min(
        caps.fixed_sizes,
        key=lambda s: (abs(math.log((s.width / s.height) / aspect)), -s.pixels),
    )


def _pixel_budget(caps: ImageCapabilities, target: Size) -> Size:
    w, h = target.width, target.height
    if min(w, h) < caps.min_edge:
        factor = caps.min_edge / min(w, h)
        w, h = math.ceil(w * factor), math.ceil(h * factor)
    factor = 1.0
    if w * h > caps.max_pixels:
        factor = min(factor, math.sqrt(caps.max_pixels / (w * h)))
    if max(w, h) > caps.max_long_edge:
        factor = min(factor, caps.max_long_edge / max(w, h))
    if factor < 1.0:
        w, h = math.floor(w * factor), math.floor(h * factor)
    return Size(width=w, height=h)


def plan(caps: ImageCapabilities, target: Size, gen_request: Size | None = None) -> SizePlan:
    """Request size and post-processing for one target. The channel pack `gen_request` is used
    only by `multiple_of_16` engines (FR-025)."""
    if caps.size_mode == "multiple_of_16":
        request = _multiple_of_16(caps, target, gen_request)
    elif caps.size_mode == "fixed":
        request = _fixed(caps, target)
    else:
        request = _pixel_budget(caps, target)
    return _cover(request, target)


def fit_plan(delivered: Size, target: Size) -> SizePlan:
    """Plan for the image actually delivered (engines may not honor the request exactly)."""
    return _cover(delivered, target)


def fit(image: Image, plan_: SizePlan) -> Image:
    """Exact-target working copy: covering scale (LANCZOS) then center crop."""
    from PIL import Image as PILImage

    target = plan_.target
    width, height = image.size
    scale = max(target.width / width, target.height / height)
    if plan_.method not in ("none", "crop") and not math.isclose(scale, 1.0, rel_tol=1e-9):
        width, height = (
            max(target.width, round(width * scale)),
            max(target.height, round(height * scale)),
        )
        image = image.resize((width, height), PILImage.Resampling.LANCZOS)
    left = (width - target.width) // 2
    top = (height - target.height) // 2
    if (left, top, width, height) != (0, 0, target.width, target.height):
        image = image.crop((left, top, left + target.width, top + target.height))
    return image
