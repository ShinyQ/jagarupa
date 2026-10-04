"""Product fidelity against the library cutout (feature 007, research R5): SLP-C09.

The product crop (composite record box plus optional alpha) is compared with the original 003
cutout, trimmed to its alpha bbox exactly as the composite pasted it, rendered at the same size on
neutral grey: pHash distance, masked SSIM, mean CIEDE2000 over product pixels, embedding cosine
(when both embeddings exist) and label OCR ratio. Any available metric past its threshold fails; a
missing embedding is reported, never failed.
"""

from __future__ import annotations

import cv2
import imagehash
import numpy as np
from PIL import Image
from rapidfuzz import fuzz
from skimage.color import deltaE_ciede2000
from skimage.metrics import structural_similarity

from app.guardian.checks.base import CheckContext, CheckFn, CheckOutcome, Params, outcome
from app.guardian.checks.code._img import (
    as_rgb,
    product_rect,
    r4,
    resize_mask,
    to_gray,
    to_lab,
)
from app.guardian.checks.code.ocr import label_tokens, label_words

_MAX_CROP = 384
_GREY = 128.0


def _cutout_rgba(cutout: np.ndarray) -> np.ndarray:
    arr = np.asarray(cutout)
    if arr.dtype != np.uint8:
        arr = np.clip(arr, 0, 255).astype(np.uint8)
    if arr.ndim == 2:
        arr = np.repeat(arr[..., None], 3, axis=2)
    if arr.shape[2] == 3:
        alpha = np.full(arr.shape[:2] + (1,), 255, np.uint8)
        arr = np.concatenate([arr, alpha], axis=2)
    return arr


def _trim_alpha(rgba: np.ndarray) -> np.ndarray:
    # Same alpha threshold as the 006 `trim_cutout` (ALPHA_TRIM), so both see the same box.
    ys, xs = np.nonzero(rgba[..., 3] > 8)
    if ys.size == 0:
        return rgba
    return rgba[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]


def _on_grey(rgb: np.ndarray, mask: np.ndarray) -> np.ndarray:
    m = mask[..., None]
    out = rgb.astype(np.float32) * m + _GREY * (1.0 - m)
    return np.clip(out, 0, 255).astype(np.uint8)


def _apply_saturation(rgb: np.ndarray, factor: float) -> np.ndarray:
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV).astype(np.float32)
    hsv[..., 1] = np.clip(hsv[..., 1] * factor, 0, 255)
    return cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)


def crops(cx: CheckContext) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
    """Equal-size `(orig, cand, mask)`: original cutout on grey, candidate crop, product mask.

    The cutout is trimmed to its alpha bbox, as the 006 composite pastes it, so it maps onto the
    product box pixel for pixel; a box cut by the frame edge compares only the visible part."""
    if cx.cutout is None or cx.product_box is None:
        return None
    image = as_rgb(cx.image)
    h, w = image.shape[:2]
    rgba = _trim_alpha(_cutout_rgba(cx.cutout))
    rh, rw = rgba.shape[:2]
    fx0, fy0, fx1, fy1 = product_rect(cx.product_box, w, h, rw / float(rh))
    x0, y0 = (
        int(np.clip(np.floor(fx0 + 0.5), 0, w - 1)),
        int(np.clip(np.floor(fy0 + 0.5), 0, h - 1)),
    )
    x1 = int(np.clip(np.floor(fx1 + 0.5), x0 + 1, w))
    y1 = int(np.clip(np.floor(fy1 + 0.5), y0 + 1, h))
    # The part of the cutout that lands on the visible crop.
    sx = rw / max(fx1 - fx0, 1e-6)
    sy = rh / max(fy1 - fy0, 1e-6)
    cx0 = int(np.clip(round((x0 - fx0) * sx), 0, rw - 1))
    cy0 = int(np.clip(round((y0 - fy0) * sy), 0, rh - 1))
    cx1 = int(np.clip(round((x1 - fx0) * sx), cx0 + 1, rw))
    cy1 = int(np.clip(round((y1 - fy0) * sy), cy0 + 1, rh))
    rgba = rgba[cy0:cy1, cx0:cx1]

    cand = image[y0:y1, x0:x1]
    ch, cw = cand.shape[:2]
    scale = min(1.0, _MAX_CROP / float(max(ch, cw)))
    size = (max(8, round(cw * scale)), max(8, round(ch * scale)))
    cand = cv2.resize(cand, size, interpolation=cv2.INTER_AREA)
    rgba = cv2.resize(rgba, size, interpolation=cv2.INTER_AREA)
    mask = rgba[..., 3].astype(np.float32) / 255.0
    if cx.product_mask is not None:
        pm = resize_mask(cx.product_mask, w, h)[y0:y1, x0:x1]
        mask = np.minimum(mask, cv2.resize(pm, size, interpolation=cv2.INTER_LINEAR))
    # Both crops sit on the same neutral grey outside the product mask.
    orig = _on_grey(rgba[..., :3], mask)
    cand = _on_grey(cand, mask)
    return orig, cand, mask.astype(np.float32)


def _masked_ssim(a: np.ndarray, b: np.ndarray, mask: np.ndarray) -> float:
    ga = to_gray(a).astype(np.float64)
    gb = to_gray(b).astype(np.float64)
    win = min(7, (min(ga.shape) // 2) * 2 - 1)
    if win < 3:
        return 1.0 if np.allclose(ga, gb) else 0.0
    _, smap = structural_similarity(ga, gb, data_range=255.0, win_size=win, full=True)
    weight = mask > 0.5
    if not weight.any():
        return float(smap.mean())
    return float(smap[weight].mean())


def _cosine(a: np.ndarray, b: np.ndarray) -> float | None:
    va = np.asarray(a, dtype=np.float64).ravel()
    vb = np.asarray(b, dtype=np.float64).ravel()
    if va.size == 0 or va.size != vb.size:
        return None
    na, nb = np.linalg.norm(va), np.linalg.norm(vb)
    if na == 0 or nb == 0:
        return None
    return float(va @ vb / (na * nb))


def fidelity(cx: CheckContext, params: Params) -> CheckOutcome:
    pair = crops(cx)
    if pair is None:
        return outcome("SLP-C09", "unavailable")
    orig, cand, mask = pair
    ref = orig
    if cx.stage == "final" and cx.grade_recipe and "saturation" in cx.grade_recipe:
        try:
            # Contract: `saturation` is a delta in -1..1 (composer factor minus 1), not a factor.
            ref = _apply_saturation(orig, 1.0 + float(cx.grade_recipe["saturation"]))
        except (TypeError, ValueError):
            ref = orig

    failures: list[str] = []
    metrics: dict[str, float] = {}
    out_params: dict[str, str | int | float | bool] = {}

    dist = int(imagehash.phash(Image.fromarray(ref)) - imagehash.phash(Image.fromarray(cand)))
    metrics["phash"] = float(dist)
    if dist > float(params.get("phashMax", 8)):
        failures.append("phash")

    ssim = _masked_ssim(ref, cand, mask)
    metrics["ssim"] = r4(ssim)
    ssim_min = float(
        params.get("ssimMinComposited", 0.9)
        if cx.composited
        else params.get("ssimMinRendered", 0.8)
    )
    if ssim < ssim_min:
        failures.append("ssim")

    product = mask > 0.5
    delta = deltaE_ciede2000(to_lab(ref), to_lab(cand))
    mean_de = float(delta[product].mean()) if product.any() else float(delta.mean())
    metrics["deltaE"] = r4(mean_de)
    de_max = float(
        params.get("deltaEMaxFinal", 6) if cx.stage == "final" else params.get("deltaEMax", 4)
    )
    if mean_de > de_max:
        failures.append("deltaE")

    cos = None
    if cx.product_embedding is not None and cx.cutout_embedding is not None:
        cos = _cosine(cx.product_embedding, cx.cutout_embedding)
    if cos is None:
        out_params["embedding"] = "missing"
    else:
        metrics["cosine"] = r4(cos)
        if cos < float(params.get("cosineMin", 0.85)):
            failures.append("cosine")

    if cx.label_text and cx.ocr is not None:
        words = label_words(cx, min_length=1)
        if words:
            # Order-free: OCR reading order across label lines differs from the stored text.
            seen = label_tokens(" ".join(w.text for w in words))
            ratio = fuzz.token_sort_ratio(seen, label_tokens(cx.label_text)) / 100.0
            metrics["labelRatio"] = r4(ratio)
            if ratio < float(params.get("labelRatioMin", 0.9)):
                failures.append("label")

    out_params["deltaE"] = round(mean_de, 1)
    out_params["ssim"] = round(ssim, 2)
    return outcome(
        "SLP-C09",
        "fail" if failures else "pass",
        metrics=metrics,
        params=out_params,
        region=cx.product_box if failures else None,
        evidence=",".join(failures) or None,
        crops={"orig": ref, "cand": cand},
    )


CHECKS: dict[str, CheckFn] = {"SLP-C09": fidelity}
