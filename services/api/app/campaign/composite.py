"""Composite-back of the original product cutout (FR-034, FR-035, research R6).

Pillow + NumPy (OpenCV for the product search and the erase step). Product pixels in a candidate
come only from the original cutout: inside the alpha core (silhouette eroded by `core_erode_px`)
the output equals the cutout exactly. Around the core the alpha is feathered inward by 1 to 2 px,
the model's pixels (and its contact shadow) are kept outside the silhouette, and a Reinhard LAB
match nudges only the edge band toward the scene, capped at `delta_e_cap`. Generate-only scenes get
a code contact shadow cast away from the shot spec light source at 30 to 50% opacity.

The cutout is trimmed to its alpha bbox once (`trim_cutout`), so the composite box is the tight
product box every later step (Guardian fidelity, Composer re-paste) crops. Image engines do not
reliably honor the edit mask and may paint their own copy of the product somewhere else, so
`place_product` searches the generated scene for the product (multi-scale masked template match of
the cutout) and, when found, pastes the real cutout over it, erasing whatever part of the model's
product the cutout does not cover. The real pixels replace the generated product; they never add a
second one (constitution IV, research R6).
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

Box = tuple[int, int, int, int]

# Alpha above this counts as product when trimming (same threshold as the Guardian fidelity crop).
ALPHA_TRIM = 8
# Product search in the generated scene: masked TM_CCOEFF_NORMED on blurred Lab at 256 px.
# Calibrated on 22 dev raws 2026-10-04: right locations scored 0.83 to 0.96, wrong ones 0.65 max.
DETECT_MIN_SCORE = 0.75
# Parts search (only when the whole cutout scores below DETECT_MIN_SCORE, no width stretch): right
# parts scored 0.89 to 0.98, wrong ones 0.73 max (a cutout that also holds a tray).
PARTS_MIN_SCORE = 0.86
_PART = 0.6
_PART_ORIGINS = ((0.0, 0.0), (0.4, 0.0), (0.0, 0.4), (0.4, 0.4), (0.2, 0.2))
_DETECT_LONG_EDGE = 256
_DETECT_BLUR = 1.2
_DETECT_STEPS = 14
_DETECT_STRETCH = (0.88, 1.0, 1.12)
_DETECT_SCALE_RANGE = (0.45, 1.8)  # share of the planned product height
_COVER_PAD = 1.03
# Segmenter masks saturate at 254, not 255: alpha at or above this is opaque product (the core).
OPAQUE_ALPHA = 250 / 255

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


def alpha_bbox(alpha: np.ndarray, threshold: int = ALPHA_TRIM) -> tuple[int, int, int, int] | None:
    """`(x0, y0, x1, y1)` (exclusive end) of the alpha above `threshold`; None when empty."""
    ys, xs = np.nonzero(alpha > threshold)
    if ys.size == 0:
        return None
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def trim_cutout(cutout_rgba: bytes) -> tuple[bytes, tuple[int, int]]:
    """The cutout cropped to its alpha bbox and its size. Returned unchanged when already tight,
    so trimming twice is a no-op."""
    img = _open(cutout_rgba, "RGBA")
    bbox = alpha_bbox(np.asarray(img.getchannel("A")))
    if bbox is None or bbox == (0, 0, *img.size):
        return cutout_rgba, img.size
    tight = img.crop(bbox)
    return _png(tight), tight.size


@dataclass(frozen=True)
class Placement:
    """Where the cutout goes: the shot spec box (`planned`) or over the product the engine painted
    (`detected`, with the painted product's box to erase first)."""

    box: Box
    source: str  # planned | detected
    score: float  # best match of the cutout in the generated scene (-1: not searched)
    erase: Box | None = None


def _to_lab(rgb: np.ndarray) -> np.ndarray:
    import cv2

    return cv2.cvtColor(np.ascontiguousarray(rgb), cv2.COLOR_RGB2LAB).astype(np.float32)


def _parts(t: np.ndarray) -> list[tuple[np.ndarray, float, float]]:
    """The whole template, or (parts search) its four 60% corners and center: a cutout that also
    holds a prop (tray, mortar) still finds the product the engine drew without the prop."""
    th, tw = t.shape[:2]
    out: list[tuple[np.ndarray, float, float]] = []
    for ox, oy in _PART_ORIGINS:
        x0, y0 = round(ox * tw), round(oy * th)
        part = t[y0 : y0 + round(_PART * th), x0 : x0 + round(_PART * tw)]
        if min(part.shape[:2]) >= 8 and (part[..., 3] > 200).mean() > 0.5:
            out.append((part, ox, oy))
    return out


def locate_product(
    scene: Image.Image, cutout: Image.Image, planned: Box, *, parts: bool = False
) -> tuple[tuple[float, float, float, float], float] | None:
    """Best `(box, score)` of the cutout in the scene (box in frame pixels, width possibly
    stretched by up to 12%), searched at 45% to 180% of the planned product height. `parts`
    matches parts of the cutout instead of the whole (the box is still the whole cutout's)."""
    import cv2

    fw, fh = scene.size
    cw, ch = cutout.size
    if fw < 16 or fh < 16 or cw < 2 or ch < 2:
        return None
    s = _DETECT_LONG_EDGE / max(fw, fh)
    sw, sh = max(16, round(fw * s)), max(16, round(fh * s))
    small = cv2.GaussianBlur(
        np.asarray(scene.convert("RGB").resize((sw, sh), Image.Resampling.BOX)),
        (0, 0),
        _DETECT_BLUR,
    )
    lab = _to_lab(small)
    if float(lab.reshape(-1, 3).std(axis=0).max()) < 1.0:
        return None  # a featureless frame holds no product
    planned_frac = max(1, planned[3]) / fh
    lo = max(0.06, planned_frac * _DETECT_SCALE_RANGE[0])
    hi = min(0.95, planned_frac * _DETECT_SCALE_RANGE[1])
    rgba = np.asarray(cutout.convert("RGBA"))
    best: tuple[float, tuple[float, float, float, float]] | None = None
    for frac in np.geomspace(lo, max(lo, hi), _DETECT_STEPS):
        th = round(sh * frac)
        for stretch in (1.0,) if parts else _DETECT_STRETCH:
            tw = round(th * cw / ch * stretch)
            if tw < 8 or th < 8 or tw > sw or th > sh:
                continue
            full = cv2.resize(rgba, (tw, th), interpolation=cv2.INTER_AREA)
            full = np.dstack(
                [
                    cv2.GaussianBlur(np.ascontiguousarray(full[..., :3]), (0, 0), _DETECT_BLUR),
                    full[..., 3],
                ]
            )
            for t, ox, oy in _parts(full) if parts else [(full, 0.0, 0.0)]:
                mask = (t[..., 3] > 200).astype(np.float32)
                if mask.sum() < 16:
                    continue
                res = cv2.matchTemplate(
                    lab,
                    _to_lab(t[..., :3]),
                    cv2.TM_CCOEFF_NORMED,
                    mask=np.repeat(mask[..., None], 3, axis=2),
                )
                res = np.nan_to_num(res, nan=-1.0, posinf=-1.0, neginf=-1.0)
                _, score, _, loc = cv2.minMaxLoc(res)
                if best is None or score > best[0]:
                    x, y = loc[0] - round(ox * tw), loc[1] - round(oy * th)
                    best = (float(score), (x / s, y / s, tw / s, th / s))
    if best is None:
        return None
    return best[1], best[0]


def base_anchor(cutout: Image.Image) -> float:
    """Normalized x of where the product stands (opaque centroid of its bottom 15% rows); the
    cover box grows from this point, so a cutout whose bbox also holds a prop stays aligned."""
    alpha = np.asarray(cutout.getchannel("A"))
    rows = alpha[int(alpha.shape[0] * 0.85) :] > 200
    xs = np.nonzero(rows)[1]
    if xs.size == 0 or alpha.shape[1] < 2:
        return 0.5
    return float(xs.mean() / (alpha.shape[1] - 1))


def cover_box(
    found: tuple[float, float, float, float],
    cutout_wh: tuple[int, int],
    size: tuple[int, int],
    anchor_x: float = 0.5,
) -> Box:
    """Cutout-aspect box covering `found`, grown from the product's base point (`anchor_x` on
    the bottom edge: products stand on a surface), padded 3% so the painted edges stay hidden.
    It is not pushed back into the frame (that would move the real product off the painted one):
    a product the engine drew at the frame edge stays cut by the edge, and every later step
    reconstructs the cut part from the cutout aspect."""
    fw, fh = size
    dx, dy, dw, dh = found
    aspect = max(1, cutout_wh[0]) / max(1, cutout_wh[1])
    h = max(dh, dw / aspect) * _COVER_PAD
    w = h * aspect
    limit = min(fw * 0.95 / w, fh * 0.95 / h, 1.0)
    w, h = max(1.0, w * limit), max(1.0, h * limit)
    base_x, bottom = dx + anchor_x * dw, dy + dh + (h - h / _COVER_PAD) / 2
    return (
        int(round(base_x - anchor_x * w)),
        int(round(bottom - h)),
        int(round(w)),
        int(round(h)),
    )


def place_product(
    generated: bytes,
    cutout_rgba: bytes,
    planned: Box,
    *,
    min_score: float = DETECT_MIN_SCORE,
    parts_min_score: float = PARTS_MIN_SCORE,
) -> Placement:
    """Where to paste the (trimmed) cutout. When the engine painted the product (whole cutout
    match at or above `min_score`, else a part match at or above `parts_min_score`), cover that
    product with the real one and erase its uncovered rest; otherwise use the planned box."""
    scene = _open(generated, "RGB")
    cutout = _open(cutout_rgba, "RGBA")
    found = locate_product(scene, cutout, planned)
    if found is not None and found[1] < min_score:
        part = locate_product(scene, cutout, planned, parts=True)
        if part is not None and part[1] >= parts_min_score:
            found = part
    if found is None:
        return Placement(box=planned, source="planned", score=-1.0)
    box, score = found
    if score < min_score:
        return Placement(box=planned, source="planned", score=score)
    x, y, w, h = (int(round(v)) for v in box)
    return Placement(
        box=cover_box(box, cutout.size, scene.size, base_anchor(cutout)),
        source="detected",
        score=score,
        erase=(x, y, w, h),
    )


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


def _blit(dst: np.ndarray, src: np.ndarray, ox: int, oy: int) -> None:
    """`dst[oy:, ox:] |= src`, clipped to `dst`."""
    h, w = src.shape
    x0, y0 = max(0, ox), max(0, oy)
    x1, y1 = min(dst.shape[1], ox + w), min(dst.shape[0], oy + h)
    if x1 > x0 and y1 > y0:
        dst[y0:y1, x0:x1] |= src[y0 - oy : y1 - oy, x0 - ox : x1 - ox]


def _erase_painted(frame: np.ndarray, erase: Box, box: Box, cut: Image.Image) -> int:
    """Inpaint the engine's own product (cutout silhouette fitted to `erase`, dilated 3%) and the
    paste area from the surrounding scene, in place, before the real cutout is pasted at `box`.
    Returns the painted pixels the real cutout does not cover (0: nothing showed)."""
    import cv2

    fh, fw = frame.shape[:2]
    ex, ey, ew, eh = erase
    x, y, w, h = box
    grow = max(2, round(0.03 * max(ew, eh)))
    rx0, ry0 = max(0, min(ex, x) - grow - 4), max(0, min(ey, y) - grow - 4)
    rx1, ry1 = min(fw, max(ex + ew, x + w) + grow + 4), min(fh, max(ey + eh, y + h) + grow + 4)
    if rx1 <= rx0 or ry1 <= ry0 or ew < 1 or eh < 1:
        return 0
    rw, rh = rx1 - rx0, ry1 - ry0
    alpha = cut.getchannel("A")
    painted = np.zeros((rh, rw), bool)
    _blit(
        painted,
        np.asarray(alpha.resize((ew, eh), Image.Resampling.BILINEAR)) >= 128,
        ex - rx0,
        ey - ry0,
    )
    painted = _morph(painted, grow, grow=True)
    ours = np.zeros((rh, rw), bool)
    _blit(ours, np.asarray(alpha) > 0, x - rx0, y - ry0)
    shows = int((painted & ~ours).sum())
    if shows == 0:
        return 0
    hole = painted | ours
    region = frame[ry0:ry1, rx0:rx1]
    # The fill under the pasted core is never seen: inpaint at <= 384 px and upsample.
    k = min(1.0, 384 / max(rw, rh))
    sw, sh = max(1, round(rw * k)), max(1, round(rh * k))
    small = cv2.resize(
        np.clip(region, 0, 255).astype(np.uint8), (sw, sh), interpolation=cv2.INTER_AREA
    )
    small_hole = cv2.resize(hole.astype(np.uint8) * 255, (sw, sh), interpolation=cv2.INTER_NEAREST)
    small_hole = cv2.dilate(small_hole, np.ones((3, 3), np.uint8))
    filled = cv2.inpaint(small, small_hole, 3, cv2.INPAINT_TELEA)
    up = cv2.resize(filled, (rw, rh), interpolation=cv2.INTER_LINEAR).astype(np.float32)
    region[hole] = up[hole]
    return shows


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
    erase: Box | None = None,
) -> tuple[bytes, dict[str, Any]]:
    """Paste the original cutout back onto the generated scene; returns (PNG bytes, record).
    `erase`: box of the product the engine painted itself (`place_product`), removed first so the
    real product replaces it instead of standing next to it."""
    scene = _open(generated, "RGB")
    fw, fh = scene.size
    x, y, w, h = (int(v) for v in box)
    cut = _fit(_open(cutout_rgba, "RGBA"), w, h)
    frame = np.asarray(scene, dtype=np.float32).copy()

    erased = 0
    if erase is not None:
        erased = _erase_painted(frame, tuple(int(v) for v in erase), (x, y, w, h), cut)  # type: ignore[arg-type]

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
        core = _morph(silhouette, core_erode_px, grow=False) & (alpha >= OPAQUE_ALPHA)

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
    if erase is not None:
        record["erasedPx"] = erased
    return _png(result), record
