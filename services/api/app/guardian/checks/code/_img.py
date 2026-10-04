"""Pixel helpers shared by the Guardian code checks (feature 007, research R3). numpy, OpenCV and
scikit-image only; every helper is deterministic and works on RGB `uint8` arrays."""

from __future__ import annotations

import cv2
import numpy as np

from app.brand.color import rgb_array_to_lab
from app.guardian.checks.base import Box, clamp_box


def as_rgb(image: np.ndarray) -> np.ndarray:
    """RGB `uint8` (H, W, 3) from gray, RGB or RGBA input."""
    arr = np.asarray(image)
    if arr.dtype != np.uint8:
        arr = np.clip(arr, 0, 255).astype(np.uint8)
    if arr.ndim == 2:
        return np.repeat(arr[..., None], 3, axis=2)
    if arr.shape[2] == 4:
        return np.ascontiguousarray(arr[..., :3])
    return arr


def downscale(image: np.ndarray, max_side: int) -> np.ndarray:
    """Area downscale so the longest side is at most `max_side` (never upscales)."""
    h, w = image.shape[:2]
    scale = max_side / float(max(h, w))
    if scale >= 1.0:
        return image
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    return cv2.resize(image, size, interpolation=cv2.INTER_AREA)


def to_lab(rgb: np.ndarray) -> np.ndarray:
    return rgb_array_to_lab(as_rgb(rgb).astype(np.float64))


def to_gray(rgb: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(as_rgb(rgb), cv2.COLOR_RGB2GRAY)


def product_rect(
    box: Box, width: int, height: int, aspect: float, tol_px: float = 1.5
) -> tuple[float, float, float, float]:
    """Full product rectangle `(x0, y0, x1, y1)` in pixels (may extend past the frame) of a
    normalized product box that was clipped at the frame edge: the composite pastes the tight
    cutout at its own aspect, so a side that touches the edge and falls short of that aspect is
    restored. Boxes that are not short (or not at an edge) come back unchanged."""
    x0, y0 = box[0] * width, box[1] * height
    x1, y1 = (box[0] + box[2]) * width, (box[1] + box[3]) * height
    bw, bh = x1 - x0, y1 - y0
    if aspect <= 0 or bw <= 0 or bh <= 0:
        return x0, y0, x1, y1
    at_left, at_right = x0 <= 0.5, x1 >= width - 0.5
    at_top, at_bottom = y0 <= 0.5, y1 >= height - 0.5
    if bh * aspect - bw > tol_px and (at_left or at_right):
        full = bh * aspect
        if at_left and not at_right:
            x0 = x1 - full
        elif at_right and not at_left:
            x1 = x0 + full
        else:
            x0, x1 = (x0 + x1 - full) / 2, (x0 + x1 + full) / 2
    elif bw / aspect - bh > tol_px and (at_top or at_bottom):
        full = bw / aspect
        if at_top and not at_bottom:
            y0 = y1 - full
        elif at_bottom and not at_top:
            y1 = y0 + full
        else:
            y0, y1 = (y0 + y1 - full) / 2, (y0 + y1 + full) / 2
    return x0, y0, x1, y1


def box_px(box: Box, width: int, height: int) -> tuple[int, int, int, int]:
    """Normalized `[x, y, w, h]` to integer pixel `(x0, y0, x1, y1)` with at least one pixel."""
    x, y, w, h = box
    x0 = int(np.clip(np.floor(x * width), 0, max(width - 1, 0)))
    y0 = int(np.clip(np.floor(y * height), 0, max(height - 1, 0)))
    x1 = int(np.clip(np.ceil((x + w) * width), x0 + 1, width))
    y1 = int(np.clip(np.ceil((y + h) * height), y0 + 1, height))
    return x0, y0, x1, y1


def mask_bbox(mask: np.ndarray) -> Box | None:
    """Normalized bbox of the true pixels of a boolean mask."""
    ys, xs = np.nonzero(mask)
    if ys.size == 0:
        return None
    h, w = mask.shape[:2]
    return clamp_box(
        (
            xs.min() / w,
            ys.min() / h,
            (xs.max() + 1 - xs.min()) / w,
            (ys.max() + 1 - ys.min()) / h,
        )
    )


def union_box(boxes: list[Box]) -> Box | None:
    if not boxes:
        return None
    x0 = min(b[0] for b in boxes)
    y0 = min(b[1] for b in boxes)
    x1 = max(b[0] + b[2] for b in boxes)
    y1 = max(b[1] + b[3] for b in boxes)
    return clamp_box((x0, y0, x1 - x0, y1 - y0))


def box_center(box: Box) -> tuple[float, float]:
    return box[0] + box[2] / 2.0, box[1] + box[3] / 2.0


def point_in_box(point: tuple[float, float], box: Box | None) -> bool:
    if box is None:
        return False
    x, y = point
    return box[0] <= x <= box[0] + box[2] and box[1] <= y <= box[1] + box[3]


def resize_mask(mask: np.ndarray, width: int, height: int) -> np.ndarray:
    m = np.asarray(mask, dtype=np.float32)
    if m.ndim == 3:
        m = m[..., 0]
    if m.shape[:2] == (height, width):
        return m
    return cv2.resize(m, (width, height), interpolation=cv2.INTER_LINEAR)


def edge_centroid(gray: np.ndarray) -> tuple[float, float]:
    """Normalized centroid of Sobel gradient energy (saliency-free subject proxy)."""
    g = gray.astype(np.float32)
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    energy = np.hypot(gx, gy)
    total = float(energy.sum())
    h, w = gray.shape[:2]
    if total <= 1e-6:
        return 0.5, 0.5
    ys, xs = np.mgrid[0:h, 0:w]
    cx = float((energy * (xs + 0.5)).sum() / total) / w
    cy = float((energy * (ys + 0.5)).sum() / total) / h
    return cx, cy


def r4(value: float) -> float:
    return round(float(value), 4)
