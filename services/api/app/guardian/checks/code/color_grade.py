"""Color and grade checks (feature 007, doc 20 section 3): SLP-C01 colorfulness, SLP-C02 saturation
clipping, SLP-C03 teal-orange split, SLP-C05 HDR and halo proxy, SLP-C06 noise floor."""

from __future__ import annotations

import math

import cv2
import numpy as np

from app.guardian.checks.base import CheckContext, CheckFn, CheckOutcome, Params, outcome
from app.guardian.checks.code._img import as_rgb, downscale, r4, to_gray, to_lab

_SIDE = 512
_NOISE_SIDE = 2048


def colorfulness_value(image: np.ndarray) -> float:
    """Hasler and Suesstrunk (2003) M on an RGB image."""
    rgb = downscale(as_rgb(image), _SIDE).astype(np.float64)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    rg = r - g
    yb = 0.5 * (r + g) - b
    return float(
        math.sqrt(rg.std() ** 2 + yb.std() ** 2) + 0.3 * math.sqrt(rg.mean() ** 2 + yb.mean() ** 2)
    )


def colorfulness(cx: CheckContext, params: Params) -> CheckOutcome:
    m = colorfulness_value(cx.image)
    limit = float(params.get("absMax", 82))
    metrics = {"colorfulness": r4(m)}
    if cx.reference_colorfulness and cx.reference_colorfulness > 0:
        rel = float(params.get("relMax", 1.25)) * float(cx.reference_colorfulness)
        metrics["relLimit"] = r4(rel)
        limit = min(limit, rel)
    return outcome(
        "SLP-C01",
        "fail" if m > limit else "pass",
        metrics=metrics,
        params={"colorfulness": round(m, 1)},
    )


def clipping(cx: CheckContext, params: Params) -> CheckOutcome:
    rgb = downscale(as_rgb(cx.image), _SIDE)
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    s = hsv[..., 1].astype(np.float32) / 255.0
    v = hsv[..., 2].astype(np.float32) / 255.0
    share = float(np.mean((s > 0.85) & (v > 0.5)))
    return outcome(
        "SLP-C02",
        "fail" if share > float(params.get("maxClipShare", 0.06)) else "pass",
        metrics={"clipShare": r4(share)},
        params={"clipPct": round(share * 100, 1)},
    )


def teal_orange(cx: CheckContext, params: Params) -> CheckOutcome:
    rgb = downscale(as_rgb(cx.image), _SIDE)
    lab = to_lab(rgb)
    lightness = lab[..., 0]
    chroma = np.hypot(lab[..., 1], lab[..., 2])
    # OpenCV hue is 0..179 for uint8; doubled to degrees.
    hue = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)[..., 0].astype(np.float32) * 2.0
    colored = chroma > 5.0
    shadows = lightness < 35
    highlights = lightness > 60
    teal = shadows & colored & (hue >= 170) & (hue <= 210)
    orange = highlights & colored & (hue >= 15) & (hue <= 40)
    teal_share = float(teal.sum() / max(int(shadows.sum()), 1))
    orange_share = float(orange.sum() / max(int(highlights.sum()), 1))
    limit = float(params.get("maxShare", 0.35))
    failed = teal_share > limit and orange_share > limit
    return outcome(
        "SLP-C03",
        "fail" if failed else "pass",
        metrics={"tealShare": r4(teal_share), "orangeShare": r4(orange_share)},
        params={"tealPct": round(teal_share * 100, 1), "orangePct": round(orange_share * 100, 1)},
    )


def halo(cx: CheckContext, params: Params) -> CheckOutcome:
    rgb = as_rgb(cx.image)
    orig_side = max(rgb.shape[:2])
    small = downscale(rgb, _SIDE)
    scale = max(small.shape[:2]) / float(orig_side)
    lightness = to_lab(small)[..., 0].astype(np.float32)
    sigma = max(1.0, 25.0 * scale)
    lce = float(np.mean(np.abs(lightness - cv2.GaussianBlur(lightness, (0, 0), sigma))))

    # Overshoot rings: a median filter keeps clean steps but removes thin bright or dark rims, so
    # the residual next to strong edges measures halo amplitude in L* units.
    l8 = np.clip(lightness * 2.55, 0, 255).astype(np.uint8)
    k = 5
    med = cv2.medianBlur(l8, k).astype(np.float32) / 2.55
    gx = cv2.Sobel(lightness, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(lightness, cv2.CV_32F, 0, 1, ksize=3)
    grad = np.hypot(gx, gy)
    strong = grad > max(float(np.percentile(grad, 95)), 40.0)
    ring = 0.0
    if strong.any():
        band = cv2.dilate(strong.astype(np.uint8), np.ones((k, k), np.uint8)) > 0
        residual = np.abs(lightness - med)[band]
        if residual.size:
            ring = float(np.percentile(residual, 95))
    failed = lce > float(params.get("maxLce", 22)) or ring > float(params.get("maxRing", 8))
    return outcome(
        "SLP-C05",
        "fail" if failed else "pass",
        metrics={"lce": r4(lce), "ring": r4(ring)},
        params={"ring": round(ring, 1)},
    )


def noise_sigma(image: np.ndarray) -> float:
    """Immerkaer (1996) fast noise sigma on the flattest half of a grayscale image (0..255)."""
    gray = to_gray(downscale(as_rgb(image), _NOISE_SIDE)).astype(np.float32)
    h, w = gray.shape
    if h < 8 or w < 8:
        return 0.0
    kernel = np.array([[1, -2, 1], [-2, 4, -2], [1, -2, 1]], dtype=np.float32)
    lap = np.abs(cv2.filter2D(gray, cv2.CV_32F, kernel, borderType=cv2.BORDER_REFLECT))[1:-1, 1:-1]
    smooth = cv2.GaussianBlur(gray, (0, 0), 2.0)
    gx = cv2.Sobel(smooth, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(smooth, cv2.CV_32F, 0, 1, ksize=3)
    grad = np.hypot(gx, gy)[1:-1, 1:-1]
    flat = grad <= np.percentile(grad, 50)
    values = lap[flat] if flat.any() else lap.ravel()
    return float(math.sqrt(math.pi / 2.0) / 6.0 * values.mean())


def noise_floor(cx: CheckContext, params: Params) -> CheckOutcome:
    sigma = noise_sigma(cx.image)
    return outcome(
        "SLP-C06",
        "fail" if sigma < float(params.get("minSigma", 1.0)) else "pass",
        metrics={"sigma": r4(sigma)},
        params={"sigma": round(sigma, 1)},
    )


CHECKS: dict[str, CheckFn] = {
    "SLP-C01": colorfulness,
    "SLP-C02": clipping,
    "SLP-C03": teal_orange,
    "SLP-C05": halo,
    "SLP-C06": noise_floor,
}
