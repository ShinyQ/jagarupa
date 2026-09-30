"""Composite grounding of the re-pasted product (feature 007, doc 20 section 3): SLP-C12.

Contact shadow: mean L* in a thin band just under the product box must be at least
`shadowDeltaMin` lower than the same band left and right of the product. Color match: Euclidean
distance between the mean LAB of the product and of a scene ring around it at most `labOffsetMax`.
"""

from __future__ import annotations

import numpy as np

from app.guardian.checks.base import CheckContext, CheckFn, CheckOutcome, Params, outcome
from app.guardian.checks.code._img import as_rgb, box_px, downscale, r4, resize_mask, to_lab

_SIDE = 768


def grounding(cx: CheckContext, params: Params) -> CheckOutcome:
    if cx.product_box is None:
        return outcome("SLP-C12", "unavailable")
    small = downscale(as_rgb(cx.image), _SIDE)
    lab = to_lab(small)
    lightness = lab[..., 0]
    h, w = lightness.shape
    x0, y0, x1, y1 = box_px(cx.product_box, w, h)
    bw, bh = x1 - x0, y1 - y0
    metrics: dict[str, float] = {}
    failures: list[str] = []

    band_h = max(3, round(0.06 * bh))
    by0, by1 = y1, min(h, y1 + band_h)
    side = max(3, bw // 2)
    if by1 - by0 >= 2:
        inner = slice(x0 + bw // 10, max(x0 + bw // 10 + 1, x1 - bw // 10))
        under = lightness[by0:by1, inner]
        left = lightness[by0:by1, max(0, x0 - side) : x0]
        right = lightness[by0:by1, x1 : min(w, x1 + side)]
        around = np.concatenate([left.ravel(), right.ravel()])
        if under.size and around.size:
            delta = float(around.mean() - under.mean())
            metrics["shadowDelta"] = r4(delta)
            if delta < float(params.get("shadowDeltaMin", 5)):
                failures.append("shadow")

    obj_mask = np.zeros((h, w), dtype=bool)
    if cx.product_mask is not None:
        obj_mask = resize_mask(cx.product_mask, w, h) > 0.5
    if not obj_mask.any():
        mx, my = bw // 5, bh // 5
        obj_mask[y0 + my : max(y0 + my + 1, y1 - my), x0 + mx : max(x0 + mx + 1, x1 - mx)] = True
    pad = max(3, round(0.15 * max(bw, bh)))
    ring = np.zeros((h, w), dtype=bool)
    ring[max(0, y0 - pad) : min(h, y1 + pad), max(0, x0 - pad) : min(w, x1 + pad)] = True
    ring[y0:y1, x0:x1] = False
    if ring.any():
        offset = float(np.linalg.norm(lab[obj_mask].mean(axis=0) - lab[ring].mean(axis=0)))
        metrics["labOffset"] = r4(offset)
        if offset > float(params.get("labOffsetMax", 8)):
            failures.append("lab")

    if not metrics:
        return outcome("SLP-C12", "unavailable")
    out_params: dict[str, str | int | float | bool] = {}
    return outcome(
        "SLP-C12",
        "fail" if failures else "pass",
        metrics=metrics,
        params=out_params,
        region=cx.product_box if failures else None,
        evidence=",".join(failures) or None,
    )


CHECKS: dict[str, CheckFn] = {"SLP-C12": grounding}
