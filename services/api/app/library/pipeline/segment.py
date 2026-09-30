"""Segment (T048, research R9, constitution IV): rembg mask on product and packaging assets,
alpha applied to the original working pixels (no regeneration), checks with reason codes, PNG
to container `cutouts`, dominant colors recomputed on the cutout. A cutout `needs_review` does
not change the asset status."""

from __future__ import annotations

import io
import logging
from collections import deque
from typing import TYPE_CHECKING

import numpy as np
from PIL import Image

from app.library.models import Cutout, Models
from app.library.pipeline.metrics import dominant_colors
from app.library.pipeline.state import AssetWork

if TYPE_CHECKING:
    from app.library.config import CutoutCfg, LibraryConfig
    from app.library.ports import LibraryDeps
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)
CHECK_LONG_EDGE = 256
EDGE_MARGIN = 0.01


def _binary(mask: Image.Image, long_edge: int = CHECK_LONG_EDGE) -> np.ndarray:
    small = mask.convert("L")
    if max(small.size) > long_edge:
        small = small.copy()
        small.thumbnail((long_edge, long_edge), Image.Resampling.BILINEAR)
    return np.asarray(small) >= 128


def components(binary: np.ndarray) -> list[tuple[int, bool]]:
    """4-connected components of True pixels: (size, touches the array border)."""
    h, w = binary.shape
    seen = np.zeros_like(binary, dtype=bool)
    out: list[tuple[int, bool]] = []
    ys, xs = np.nonzero(binary)
    for y0, x0 in zip(ys.tolist(), xs.tolist(), strict=True):
        if seen[y0, x0]:
            continue
        seen[y0, x0] = True
        queue = deque([(y0, x0)])
        size, border = 0, False
        while queue:
            y, x = queue.popleft()
            size += 1
            if y == 0 or x == 0 or y == h - 1 or x == w - 1:
                border = True
            for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= ny < h and 0 <= nx < w and binary[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    queue.append((ny, nx))
        out.append((size, border))
    return out


def check_mask(mask: Image.Image, cfg: CutoutCfg) -> tuple[float, list[float] | None, list[str]]:
    """(foreground ratio, bbox [x, y, w, h] normalized, reason codes) per research R9."""
    fg = _binary(mask)
    h, w = fg.shape
    total = int(fg.sum())
    ratio = total / float(h * w) if h and w else 0.0
    if total == 0:
        return 0.0, None, ["fg_too_small"]
    reasons: list[str] = []
    if ratio < cfg.fgMin:
        reasons.append("fg_too_small")
    if ratio > cfg.fgMax:
        reasons.append("fg_too_large")
    comps = components(fg)
    if max(size for size, _ in comps) < cfg.dominantComponentMin * total:
        reasons.append("multiple_objects")
    ys, xs = np.nonzero(fg)
    y0, y1, x0, x1 = int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max())
    my, mx = max(1, int(h * EDGE_MARGIN)), max(1, int(w * EDGE_MARGIN))
    sides = sum((x0 < mx, y0 < my, x1 >= w - mx, y1 >= h - my))
    if sides > 1:
        reasons.append("touches_edge")
    crop = ~fg[y0 : y1 + 1, x0 : x1 + 1]
    holes = sum(size for size, border in components(crop) if not border)
    if holes > cfg.holesMax * crop.size:
        reasons.append("holes")
    bbox = [x0 / w, y0 / h, (x1 - x0 + 1) / w, (y1 - y0 + 1) / h]
    return round(ratio, 4), [round(v, 4) for v in bbox], reasons


async def segment(
    deps: LibraryDeps, ctx: TenantContext, work: AssetWork, config: LibraryConfig
) -> None:
    asset = work.asset
    if not config.is_product(asset.category) or asset.status == "quarantined":
        if asset.cutout.status != "none":
            asset.cutout = Cutout()
        return
    assert work.image is not None
    segmenter = deps.ai.segmenter
    models = asset.models or Models()
    asset.models = models
    models.segmenter = segmenter.name
    rgb = work.image.convert("RGB")
    try:
        work.usage.segmentations += 1
        mask = (await segmenter.mask(rgb)).convert("L")
        if mask.size != rgb.size:
            mask = mask.resize(rgb.size, Image.Resampling.BILINEAR)
    except Exception as exc:  # noqa: BLE001 - cutout failure never fails the asset
        logger.warning("segmenter failed for %s: %s", asset.id, type(exc).__name__)
        asset.cutout = Cutout(
            status="failed", reasons=["segmenter_error"], segmenter=segmenter.name
        )
        return
    ratio, bbox, reasons = check_mask(mask, config.cutout)
    cutout = Cutout(
        status="needs_review" if reasons else "ready",
        reasons=reasons,  # type: ignore[arg-type]
        foregroundRatio=ratio,
        bbox=bbox,
        segmenter=segmenter.name[:64],
    )
    if ratio > 0:
        rgba = rgb.copy()
        rgba.putalpha(mask)
        buf = io.BytesIO()
        rgba.save(buf, "PNG", optimize=True)
        cutout.file = await deps.blobs.put(
            ctx, "cutouts", f"library/{asset.id}/cutout.png", buf.getvalue(), "image/png"
        )
        c = config.colors
        colors = dominant_colors(
            rgb,
            k=c.k,
            iterations=c.iterations,
            sample_long_edge=c.sampleLongEdge,
            merge_delta_e=c.mergeDeltaE,
            alpha=mask,
        )
        if colors:
            asset.dominantColors = colors
    asset.cutout = cutout
