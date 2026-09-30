"""Skin texture proxy (feature 007, doc 20 section 3): SLP-C04. Variance of the Laplacian on the
inner region of each face, measured on the face resized to a fixed height so the value is
normalized by face size. A trigger for the vision judge (SLP-V01), never a gate."""

from __future__ import annotations

import cv2
import numpy as np

from app.guardian.checks.base import CheckContext, CheckFn, CheckOutcome, Params, clamp_box, outcome
from app.guardian.checks.code._img import as_rgb, box_px, r4, to_gray

_FACE_HEIGHT = 128


def face_lap_var(image: np.ndarray, box: tuple[float, float, float, float]) -> float | None:
    """Laplacian variance of the inner 60 percent of a face resized to 128 px height."""
    inner = clamp_box((box[0] + box[2] * 0.2, box[1] + box[3] * 0.2, box[2] * 0.6, box[3] * 0.6))
    if inner is None:
        return None
    h, w = image.shape[:2]
    x0, y0, x1, y1 = box_px(inner, w, h)
    patch = to_gray(image[y0:y1, x0:x1])
    if min(patch.shape) < 4:
        return None
    scale = _FACE_HEIGHT * 0.6 / patch.shape[0]
    size = (max(4, round(patch.shape[1] * scale)), max(4, round(patch.shape[0] * scale)))
    interp = cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC
    patch = cv2.resize(patch, size, interpolation=interp)
    return float(cv2.Laplacian(patch, cv2.CV_64F).var())


def skin_texture(cx: CheckContext, params: Params) -> CheckOutcome:
    if not cx.faces:
        return outcome("SLP-C04", "skipped")
    image = as_rgb(cx.image)
    values = [(v, b) for b in cx.faces if (v := face_lap_var(image, b)) is not None]
    if not values:
        return outcome("SLP-C04", "unavailable")
    lowest, box = min(values, key=lambda item: item[0])
    failed = lowest < float(params.get("minLapVar", 40))
    return outcome(
        "SLP-C04",
        "fail" if failed else "pass",
        metrics={"minLapVar": r4(lowest), "faces": float(len(values))},
        region=clamp_box(box) if failed else None,
    )


CHECKS: dict[str, CheckFn] = {"SLP-C04": skin_texture}
