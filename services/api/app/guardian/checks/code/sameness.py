"""Sameness against the brand's last outputs (feature 007, research R6): SLP-C08, plus the
fingerprint the engine appends to the brand history when a run returns its final candidate."""

from __future__ import annotations

import math
from typing import Any

import imagehash
import numpy as np
from PIL import Image

from app.guardian.checks.base import CheckContext, CheckFn, CheckOutcome, Params, outcome
from app.guardian.checks.code._img import as_rgb, box_center, downscale, edge_centroid, r4, to_gray

_SIDE = 512


def phash_hex(image: np.ndarray) -> str:
    return str(imagehash.phash(Image.fromarray(downscale(as_rgb(image), _SIDE))))


def subject_centroid(cx: CheckContext) -> tuple[float, float]:
    """Product box center when known, else the centroid of Sobel edge energy."""
    if cx.product_box is not None:
        return box_center(cx.product_box)
    return edge_centroid(to_gray(downscale(as_rgb(cx.image), _SIDE)))


def center_distance(centroid: tuple[float, float], width: int, height: int) -> float:
    """Distance of a normalized centroid to the canvas center over the canvas diagonal."""
    dx = (centroid[0] - 0.5) * width
    dy = (centroid[1] - 0.5) * height
    return math.hypot(dx, dy) / math.hypot(width, height)


def fingerprint(cx: CheckContext, center_dist_max: float = 0.05) -> dict[str, Any]:
    """`{phash, centroid: [x, y], centered}` of the evaluated image for the history ring."""
    centroid = subject_centroid(cx)
    w, h = cx.size
    return {
        "phash": phash_hex(cx.image),
        "centroid": [round(centroid[0], 4), round(centroid[1], 4)],
        "centered": center_distance(centroid, w, h) < center_dist_max,
    }


def _cosine(a: np.ndarray, b: np.ndarray) -> float | None:
    va = np.asarray(a, dtype=np.float64).ravel()
    vb = np.asarray(b, dtype=np.float64).ravel()
    if va.size == 0 or va.size != vb.size:
        return None
    na, nb = np.linalg.norm(va), np.linalg.norm(vb)
    if na == 0 or nb == 0:
        return None
    return float(va @ vb / (na * nb))


def sameness(cx: CheckContext, params: Params) -> CheckOutcome:
    if not cx.history:
        return outcome("SLP-C08", "skipped")
    own = imagehash.hex_to_hash(phash_hex(cx.image))
    cos_max = float(params.get("cosineMax", 0.92))
    ham_min = float(params.get("phashMin", 10))
    best_cos: float | None = None
    min_ham: int | None = None
    similar = False
    for entry in cx.history:
        cos = None
        if cx.image_embedding is not None and entry.embedding is not None:
            cos = _cosine(cx.image_embedding, entry.embedding)
            if cos is not None:
                best_cos = cos if best_cos is None else max(best_cos, cos)
        ham = None
        try:
            ham = int(own - imagehash.hex_to_hash(entry.phash))
        except (ValueError, TypeError):
            ham = None
        if ham is not None:
            min_ham = ham if min_ham is None else min(min_ham, ham)
        if (cos is not None and cos >= cos_max) or (ham is not None and ham <= ham_min):
            similar = True
    metrics: dict[str, float] = {}
    out_params: dict[str, str | int | float | bool] = {}
    if best_cos is not None:
        metrics["maxCosine"] = r4(best_cos)
        out_params["cosine"] = round(best_cos, 2)
    else:
        out_params["embedding"] = "missing"
    if min_ham is not None:
        metrics["minHamming"] = float(min_ham)
    if best_cos is None and min_ham is None:
        return outcome("SLP-C08", "unavailable", params=out_params)
    return outcome("SLP-C08", "fail" if similar else "pass", metrics=metrics, params=out_params)


CHECKS: dict[str, CheckFn] = {"SLP-C08": sameness}
