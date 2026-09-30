"""Composition checks (feature 007, doc 20 section 3): SLP-C10 dead-center composition and SLP-C11
clutter in the reserved negative-space (text) zone."""

from __future__ import annotations

import cv2
import numpy as np

from app.guardian.checks.base import (
    Box,
    CheckContext,
    CheckFn,
    CheckOutcome,
    Params,
    clamp_box,
    outcome,
)
from app.guardian.checks.code._img import as_rgb, box_px, downscale, r4, to_gray
from app.guardian.checks.code.sameness import center_distance, subject_centroid

_SIDE = 768
_RECENT = 20

ZONES: dict[str, list[Box]] = {
    "top_30": [(0.0, 0.0, 1.0, 0.30)],
    "bottom_25": [(0.0, 0.75, 1.0, 0.25)],
    "left_third": [(0.0, 0.0, 1.0 / 3.0, 1.0)],
    "right_third": [(2.0 / 3.0, 0.0, 1.0 / 3.0, 1.0)],
    "top_20_bottom_20": [(0.0, 0.0, 1.0, 0.20), (0.0, 0.80, 1.0, 0.20)],
}


def dead_center(cx: CheckContext, params: Params) -> CheckOutcome:
    centroid = subject_centroid(cx)
    w, h = cx.size
    dist = center_distance(centroid, w, h)
    recent = cx.history[-_RECENT:]
    share = sum(1 for f in recent if f.centered) / len(recent) if recent else 0.0
    failed = dist < float(params.get("centerDistMax", 0.05)) and share > float(
        params.get("centeredShareMax", 0.5)
    )
    return outcome(
        "SLP-C10",
        "fail" if failed else "pass",
        metrics={"centerDist": r4(dist), "centeredShare": r4(share)},
    )


def text_zone_clutter(cx: CheckContext, params: Params) -> CheckOutcome:
    zones = ZONES.get((cx.negative_space_zone or "").strip())
    if not zones:
        return outcome("SLP-C11", "skipped")
    gray = to_gray(downscale(as_rgb(cx.image), _SIDE))
    edges = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 1.0), 50, 150) > 0
    h, w = gray.shape
    edge_px: list[np.ndarray] = []
    lum_px: list[np.ndarray] = []
    for zone in zones:
        x0, y0, x1, y1 = box_px(zone, w, h)
        edge_px.append(edges[y0:y1, x0:x1].ravel())
        lum_px.append(gray[y0:y1, x0:x1].ravel())
    density = float(np.concatenate(edge_px).mean())
    lum_std = float(np.concatenate(lum_px).astype(np.float64).std())
    failed = density > float(params.get("edgeMax", 0.04)) or lum_std > float(
        params.get("lumStdMax", 18)
    )
    worst = int(np.argmax([e.mean() if e.size else 0.0 for e in edge_px]))
    return outcome(
        "SLP-C11",
        "fail" if failed else "pass",
        metrics={"edgeDensity": r4(density), "lumStd": r4(lum_std)},
        params={"edgePct": round(density * 100, 1)},
        region=clamp_box(zones[worst]) if failed else None,
    )


CHECKS: dict[str, CheckFn] = {"SLP-C10": dead_center, "SLP-C11": text_zone_clutter}
