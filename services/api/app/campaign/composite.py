"""Composite-back of the original product cutout (FR-034, FR-035, research R6).

Pure Pillow + NumPy. Product pixels in a candidate come only from the original cutout: inside the
alpha core (silhouette eroded by `core_erode_px`) the output equals the cutout exactly. Around the
core the alpha is feathered inward by 1 to 2 px, the model's pixels (and its contact shadow) are
kept outside the silhouette, and a Reinhard LAB match nudges only the edge band toward the scene,
capped at `delta_e_cap`. Generate-only scenes get a code contact shadow cast away from the shot spec
light source at 30 to 50% opacity.
"""

from __future__ import annotations

import io
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

Box = tuple[int, int, int, int]

# light source -> (dx share of box width, dy share of box height, ry scale, opacity, blur scale).
# The shadow falls away from the light: window light from the left casts it to the right.
SHADOW_BY_LIGHT: dict[str, tuple[float, float, float, float, float]] = {
    "window_left": (0.14, 0.0, 1.0, 0.40, 0.8),
    "window_right": (-0.14, 0.0, 1.0, 0.40, 0.8),
    "golden_hour_back": (0.0, 0.05, 1.7, 0.40, 0.9),
    "hard_sun": (0.10, 0.01, 0.9, 0.50, 0.35),
    "overcast_daylight": (0.0, 0.0, 1.0, 0.30, 1.2),
    "mixed_daylight": (0.06, 0.0, 1.0, 0.35, 1.0),
    "warm_indoor": (0.0, 0.01, 1.1, 0.35, 0.9),
}
_DEFAULT_SHADOW = (0.0, 0.0, 1.0, 0.40, 1.0)
_PLACEMENT_X = {
    "left_third": 1 / 3,
    "right_third": 2 / 3,
    "center": 0.5,
    "lower_center": 0.5,
    "lower_left": 1 / 3,
    "lower_right": 2 / 3,
}
_STD_RATIO = (0.5, 2.0)


def _open(data: bytes, mode: str) -> Image.Image:
    img = Image.open(io.BytesIO(data))
    img.load()
    return img.convert(mode)


def _png(img: Image.Image, level: int = 1) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", compress_level=level)
    return buf.getvalue()


def _fit(cutout: Image.Image, w: int, h: int) -> Image.Image:
    return cutout if cutout.size == (w, h) else cutout.resize((w, h), Image.Resampling.LANCZOS)


def placement_box(
    size: tuple[int, int], placement: str, scale: float, cutout_wh: tuple[int, int]
) -> Box:
    """(x, y, w, h) of the product in the frame: height `scale` of the frame, cutout aspect kept."""
    fw, fh = size
    cw, ch = max(1, cutout_wh[0]), max(1, cutout_wh[1])
    h = max(1, round(fh * max(0.05, min(0.95, float(scale)))))
    w = max(1, round(h * cw / ch))
    if w > int(fw * 0.9):
        w = int(fw * 0.9)
        h = max(1, round(w * ch / cw))
    cx = fw * _PLACEMENT_X.get(placement, 0.5)
    cy = fh * 0.9 - h / 2 if placement.startswith("lower") else fh * 0.55
    x = int(round(min(max(0, cx - w / 2), fw - w)))
    y = int(round(min(max(0, cy - h / 2), fh - h)))
    return x, y, w, h


def build_canvas(
    cutout_rgba: bytes,
    size: tuple[int, int],
    box: Box,
    grey: tuple[int, int, int] = (128, 128, 128),
) -> tuple[bytes, bytes]:
    """Edit canvas (cutout on neutral grey) and mask (opaque = keep product, transparent = edit)."""
    x, y, w, h = box
    cut = _fit(_open(cutout_rgba, "RGBA"), w, h)
    canvas = Image.new("RGB", size, grey)
    canvas.paste(cut, (x, y), cut)
    alpha = Image.new("L", size, 0)
    alpha.paste(cut.getchannel("A").point(lambda v: 255 if v > 0 else 0), (x, y))
    alpha = alpha.filter(ImageFilter.MaxFilter(5))  # 2 px dilation
    mask = Image.new("RGBA", size, (0, 0, 0, 0))
    mask.putalpha(alpha)
    return _png(canvas, 6), _png(mask, 6)


# sRGB <-> CIELAB (D65) ----------------------------------------------------------------------

_M = np.array(
    [
        [0.4124564, 0.3575761, 0.1804375],
        [0.2126729, 0.7151522, 0.0721750],
        [0.0193339, 0.1191920, 0.9503041],
    ]
)
_M_INV = np.linalg.inv(_M)
_WHITE = np.array([0.95047, 1.0, 1.08883])


def _rgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    c = rgb / 255.0
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    xyz = lin @ _M.T / _WHITE
    f = np.where(xyz > 216 / 24389, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    return np.stack(
        [116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])], axis=1
    )


def _lab_to_rgb(lab: np.ndarray) -> np.ndarray:
    fy = (lab[:, 0] + 16) / 116
    fx = fy + lab[:, 1] / 500
    fz = fy - lab[:, 2] / 200
    f = np.stack([fx, fy, fz], axis=1)
    xyz = np.where(f**3 > 216 / 24389, f**3, (116 * f - 16) / (24389 / 27)) * _WHITE
    lin = np.clip(xyz @ _M_INV.T, 0, 1)
    c = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)
    return c * 255.0


def _morph(mask: np.ndarray, px: int, grow: bool) -> np.ndarray:
    if px <= 0:
        return mask.copy()
    img = Image.fromarray(mask.astype(np.uint8) * 255)
    filt = ImageFilter.MaxFilter(2 * px + 1) if grow else ImageFilter.MinFilter(2 * px + 1)
    return np.asarray(img.filter(filt)) > 127


def _code_shadow(frame: np.ndarray, box: Box, light_source: str | None) -> None:
    """Darken `frame` in place with a blurred ellipse under the product box."""
    fh, fw = frame.shape[:2]
    x, y, w, h = box
    dx, dy, ry_scale, opacity, blur_scale = SHADOW_BY_LIGHT.get(light_source or "", _DEFAULT_SHADOW)
    rx = max(3.0, 0.45 * w)
    ry = max(3.0, 0.06 * h * ry_scale)
    cx = x + w / 2 + dx * w
    cy = y + h - 0.02 * h + dy * h
    blur = max(1.0, ry * blur_scale)
    pad = int(3 * blur + 2)
    x0, y0 = max(0, int(cx - rx) - pad), max(0, int(cy - ry) - pad)
    x1, y1 = min(fw, int(cx + rx) + pad + 1), min(fh, int(cy + ry) + pad + 1)
    if x1 <= x0 or y1 <= y0:
        return
    layer = Image.new("L", (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(layer).ellipse(
        [cx - rx - x0, cy - ry - y0, cx + rx - x0, cy + ry - y0], fill=255
    )
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    shade = 1.0 - opacity * (np.asarray(layer, dtype=np.float32)[..., None] / 255.0)
    frame[y0:y1, x0:x1] *= shade


def composite_back(
    generated: bytes,
    cutout_rgba: bytes,
    box: Box,
    *,
    feather_px: int = 2,
    core_erode_px: int = 3,
    ring_px: int = 6,
    delta_e_cap: float = 6.0,
    code_shadow: bool = False,
    light_source: str | None = None,
) -> tuple[bytes, dict[str, Any]]:
    """Paste the original cutout back onto the generated scene; returns (PNG bytes, record)."""
    scene = _open(generated, "RGB")
    fw, fh = scene.size
    x, y, w, h = (int(v) for v in box)
    cut = _fit(_open(cutout_rgba, "RGBA"), w, h)
    frame = np.asarray(scene, dtype=np.float32).copy()

    if code_shadow:
        _code_shadow(frame, (x, y, w, h), light_source)

    # Work region: the box plus a margin for the scene ring, clipped to the frame.
    margin = ring_px + 2
    rx0, ry0 = max(0, x - margin), max(0, y - margin)
    rx1, ry1 = min(fw, x + w + margin), min(fh, y + h + margin)
    applied = False
    if rx1 > rx0 and ry1 > ry0:
        rw, rh = rx1 - rx0, ry1 - ry0
        cut_arr = np.asarray(cut, dtype=np.float32)
        rgb = np.zeros((rh, rw, 3), np.float32)
        alpha = np.zeros((rh, rw), np.float32)
        # Paste the cutout into region coordinates, cropping any part outside the frame.
        sx0, sy0 = max(0, rx0 - x), max(0, ry0 - y)
        sx1, sy1 = min(w, rx1 - x), min(h, ry1 - y)
        if sx1 > sx0 and sy1 > sy0:
            dx0, dy0 = x + sx0 - rx0, y + sy0 - ry0
            dst = (slice(dy0, dy0 + sy1 - sy0), slice(dx0, dx0 + sx1 - sx0))
            rgb[dst] = cut_arr[sy0:sy1, sx0:sx1, :3]
            alpha[dst] = cut_arr[sy0:sy1, sx0:sx1, 3] / 255.0

        region = frame[ry0:ry1, rx0:rx1]
        silhouette = alpha >= 0.5
        core = _morph(silhouette, core_erode_px, grow=False) & (alpha >= 1.0)

        blurred = (
            np.asarray(
                Image.fromarray((alpha * 255).astype(np.uint8)).filter(
                    ImageFilter.GaussianBlur(max(0.5, feather_px / 2))
                ),
                dtype=np.float32,
            )
            / 255.0
        )
        a = np.minimum(alpha, blurred)
        a[core] = 1.0

        prod = rgb.copy()
        band = silhouette & ~core
        src_band = silhouette & ~_morph(silhouette, ring_px, grow=False)
        scene_ring = _morph(silhouette, ring_px, grow=True) & ~silhouette
        if band.any() and src_band.sum() >= 16 and scene_ring.sum() >= 16:
            src_lab = _rgb_to_lab(rgb[src_band].astype(np.float64))
            tgt_lab = _rgb_to_lab(region[scene_ring].astype(np.float64))
            mu_s, sd_s = src_lab.mean(0), src_lab.std(0) + 1e-6
            mu_t, sd_t = tgt_lab.mean(0), tgt_lab.std(0) + 1e-6
            ratio = np.clip(sd_t / sd_s, *_STD_RATIO)
            lab = _rgb_to_lab(rgb[band].astype(np.float64))
            moved = (lab - mu_s) * ratio + mu_t
            delta = moved - lab
            norm = np.linalg.norm(delta, axis=1, keepdims=True)
            delta *= np.minimum(1.0, delta_e_cap / np.maximum(norm, 1e-9))
            prod[band] = np.clip(_lab_to_rgb(lab + delta), 0, 255).astype(np.float32)
            applied = True

        a3 = a[..., None]
        out = region * (1.0 - a3) + prod * a3
        out[core] = rgb[core]
        frame[ry0:ry1, rx0:rx1] = out

    result = Image.fromarray(np.clip(np.rint(frame), 0, 255).astype(np.uint8), "RGB")
    record = {
        "box": [x, y, w, h],
        "scale": round(h / fh, 4) if fh else 0.0,
        "featherPx": int(feather_px),
        "coreErodePx": int(core_erode_px),
        "shadowSource": "code" if code_shadow else "model",
        "colorMatch": {
            "method": "reinhard_edge",
            "ringPx": int(ring_px),
            "deltaECap": float(delta_e_cap),
            "applied": applied,
        },
    }
    return _png(result), record
