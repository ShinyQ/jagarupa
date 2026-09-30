"""Code metrics (T030, T038, T048 finalize; research R4): blur, exposure, resolution, pHash,
dominant colors, final quality score and band, and retake tip selection. Deterministic numpy;
never invented by a model (FR-015, FR-017)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import TYPE_CHECKING

import imagehash
import numpy as np
from PIL import Image

from app.library.models import Cutout, DominantColor, Quality

if TYPE_CHECKING:
    from app.library.config import LibraryConfig, QualityCfg
    from app.library.pipeline.state import AssetWork

BLUR_LONG_EDGE = 1024
# Color clusters smaller than this share (edge blends, specks) are dropped before ratios.
MIN_COLOR_SHARE = 0.03


# Blur, exposure, resolution --------------------------------------------------------------------


def _gray(img: Image.Image, long_edge: int = BLUR_LONG_EDGE) -> np.ndarray:
    small = img.convert("L")
    if max(small.size) > long_edge:
        small = small.copy()
        small.thumbnail((long_edge, long_edge), Image.Resampling.LANCZOS)
    return np.asarray(small, dtype=np.float64)


def laplacian_variance(img: Image.Image) -> float:
    g = _gray(img)
    if g.shape[0] < 3 or g.shape[1] < 3:
        return 0.0
    lap = g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:] - 4.0 * g[1:-1, 1:-1]
    return float(lap.var())


def _linear(value: float, low: float, high: float) -> int:
    if high <= low:
        return 100 if value >= high else 0
    return int(round(min(100.0, max(0.0, (value - low) / (high - low) * 100.0))))


def blur_score(variance: float, cfg: QualityCfg) -> int:
    return _linear(variance, cfg.blurVarianceMin, cfg.blurVarianceMax)


def exposure(img: Image.Image, cfg: QualityCfg) -> tuple[int, list[str], float]:
    """(sub-score, flags subset of dark/bright/backlit, mean luminance 0..1)."""
    lum = _gray(img, 512) / 255.0
    mean = float(lum.mean())
    dark_share = float((lum < 0.05).mean())
    bright_share = float((lum > 0.95).mean())
    exp = cfg.exposure
    h, w = lum.shape
    center = lum[h // 4 : h - h // 4, w // 4 : w - w // 4]
    border_mask = np.ones_like(lum, dtype=bool)
    border_mask[h // 4 : h - h // 4, w // 4 : w - w // 4] = False
    border_mean = float(lum[border_mask].mean()) if border_mask.any() else mean
    center_mean = float(center.mean()) if center.size else mean

    flags: list[str] = []
    score = 100.0
    if mean < exp.darkMean:
        flags.append("dark")
        score -= (exp.darkMean - mean) / exp.darkMean * 80.0
    if mean > exp.brightMean or bright_share > exp.clipShareMax:
        flags.append("bright")
        if mean > exp.brightMean:
            score -= (mean - exp.brightMean) / max(1e-6, 1.0 - exp.brightMean) * 80.0
    # Backlit: the subject area is itself dark while the surround is much brighter (a plain dark
    # product on a white sheet is not backlit).
    backlit = center_mean < exp.darkMean and border_mean - center_mean > exp.backlitDelta
    if "dark" not in flags and backlit:
        flags.append("backlit")
        score -= 25.0
    score -= max(0.0, dark_share + bright_share - exp.clipShareMax) * 150.0
    return int(round(min(100.0, max(0.0, score)))), flags, mean


def resolution_score(size: tuple[int, int], cfg: QualityCfg) -> int:
    short = min(size)
    full, low = cfg.resolution.fullShortSide, cfg.resolution.lowShortSide
    if short >= full:
        return 100
    if short >= low:
        return int(round(40 + 60 * (short - low) / max(1, full - low)))
    return int(round(40 * short / max(1, low)))


def phash(img: Image.Image) -> str:
    return str(imagehash.phash(img.convert("RGB")))


def phash_distance(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


# Dominant colors (CIELAB k-means) ------------------------------------------------------------

_M = np.array(
    [
        [0.4124564, 0.3575761, 0.1804375],
        [0.2126729, 0.7151522, 0.0721750],
        [0.0193339, 0.1191920, 0.9503041],
    ]
)
_WHITE = np.array([0.95047, 1.0, 1.08883])


def srgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    """(N, 3) sRGB 0..1 -> CIELAB (D65)."""
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    xyz = (lin @ _M.T) / _WHITE
    eps = (6 / 29) ** 3
    f = np.where(xyz > eps, np.cbrt(xyz), xyz / (3 * (6 / 29) ** 2) + 4 / 29)
    return np.stack(
        [116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])], axis=1
    )


def _kmeans(lab: np.ndarray, k: int, iterations: int, seed: int = 7) -> np.ndarray:
    rng = np.random.default_rng(seed)
    centers = [lab[rng.integers(len(lab))]]
    for _ in range(1, k):
        d = np.min(((lab[:, None, :] - np.array(centers)[None]) ** 2).sum(-1), axis=1)
        if d.sum() <= 0:
            break
        centers.append(lab[rng.choice(len(lab), p=d / d.sum())])
    c = np.array(centers)
    labels = np.zeros(len(lab), dtype=int)
    for _ in range(max(1, iterations)):
        labels = ((lab[:, None, :] - c[None]) ** 2).sum(-1).argmin(1)
        for j in range(len(c)):
            members = lab[labels == j]
            if len(members):
                c[j] = members.mean(0)
    return labels


def dominant_colors(
    img: Image.Image,
    *,
    k: int = 5,
    iterations: int = 10,
    sample_long_edge: int = 128,
    merge_delta_e: float = 8.0,
    alpha: Image.Image | None = None,
) -> list[DominantColor]:
    """Up to `k` colors `#RRGGBB` with ratios summing to 1; masked by `alpha` when given."""
    small = img.convert("RGB").copy()
    small.thumbnail((sample_long_edge, sample_long_edge), Image.Resampling.BILINEAR)
    rgb = np.asarray(small, dtype=np.float64).reshape(-1, 3) / 255.0
    if alpha is not None:
        mask = alpha.convert("L").resize(small.size, Image.Resampling.BILINEAR)
        values = np.asarray(mask).reshape(-1)
        # Solid foreground only: soft mask edges blend with the background after resampling.
        for threshold in (250, 128):
            keep = values >= threshold
            if keep.sum() >= 16:
                rgb = rgb[keep]
                break
    if len(rgb) == 0:
        return []
    lab = srgb_to_lab(rgb)
    labels = _kmeans(lab, min(k, len(np.unique(rgb, axis=0))), iterations)
    groups = [
        [lab[labels == j].mean(0), rgb[labels == j].mean(0), int((labels == j).sum())]
        for j in np.unique(labels)
    ]
    merged = True
    while merged and len(groups) > 1:
        merged = False
        for i in range(len(groups)):
            for j in range(i + 1, len(groups)):
                if float(np.linalg.norm(groups[i][0] - groups[j][0])) < merge_delta_e:
                    ni, nj = groups[i][2], groups[j][2]
                    total = ni + nj
                    groups[i] = [
                        (groups[i][0] * ni + groups[j][0] * nj) / total,
                        (groups[i][1] * ni + groups[j][1] * nj) / total,
                        total,
                    ]
                    groups.pop(j)
                    merged = True
                    break
            if merged:
                break
    groups.sort(key=lambda g: -g[2])
    n = sum(g[2] for g in groups)
    groups = [g for g in groups if g[2] >= MIN_COLOR_SHARE * n][:k] or groups[:1]
    total = sum(g[2] for g in groups)
    out: list[DominantColor] = []
    for _, color, count in groups:
        r, g, b = (int(round(min(1.0, max(0.0, v)) * 255)) for v in color)
        out.append(DominantColor(hex=f"#{r:02X}{g:02X}{b:02X}", ratio=round(count / total, 4)))
    return out


# Quality finalization and retake tips ----------------------------------------------------------

_CUTOUT_PENALTY = {
    "fg_too_small": 45,
    "fg_too_large": 20,
    "multiple_objects": 15,
    "touches_edge": 30,
    "holes": 10,
}


def framing_score(cfg: QualityCfg, model_score: int | None, cutout: Cutout) -> int:
    parts: list[float] = []
    if model_score is not None:
        parts.append(float(model_score))
    if cutout.status in ("ready", "needs_review") and cutout.foregroundRatio is not None:
        score = 100.0 - sum(_CUTOUT_PENALTY.get(r, 0) for r in cutout.reasons)
        if cutout.foregroundRatio < 0.15:
            score -= (0.15 - cutout.foregroundRatio) / 0.15 * 30.0
        parts.append(max(0.0, score))
    if not parts:
        return cfg.framingDefault
    return int(round(sum(parts) / len(parts)))


def combine(cfg: QualityCfg, subs: dict[str, int]) -> int:
    total_weight = sum(cfg.weights.values()) or 1.0
    value = sum(cfg.weights.get(name, 0.0) * subs.get(name, 0) for name in cfg.weights)
    return int(round(min(100.0, max(0.0, value / total_weight))))


def _fallback_tip(subs: dict[str, int], luminance: float) -> str:
    worst = min(("blur", "exposure", "resolution", "framing"), key=lambda n: subs.get(n, 100))
    return {
        "blur": "RT-BLUR",
        "exposure": "RT-DARK" if luminance < 0.5 else "RT-BRIGHT",
        "resolution": "RT-LOWRES",
        "framing": "RT-CLUTTER",
    }[worst]


def select_tips(
    config: LibraryConfig,
    *,
    band: str,
    subs: dict[str, int],
    exposure_flags: Iterable[str] = (),
    framing_issues: Iterable[str] = (),
    cutout_reasons: Iterable[str] = (),
    model_tips: Sequence[str] = (),
    luminance: float = 0.5,
) -> list[str]:
    """T038: code triggers plus model tips, deduplicated, ordered by catalog severity, at most
    `maxTips`, only for `fair` and `poor` (at least one tip then, FR-016)."""
    if band == "good":
        return []
    catalog = config.retakeTips.catalog
    flags, issues, reasons = set(exposure_flags), set(framing_issues), set(cutout_reasons)
    chosen: set[str] = {tip for tip in model_tips if tip in config.retakeTips.ids}
    for tip in catalog:
        t = tip.trigger
        if t.subScore is not None and t.below is not None and subs.get(t.subScore, 100) < t.below:
            chosen.add(tip.id)
        if t.exposure is not None and t.exposure in flags:
            chosen.add(tip.id)
        if t.framingIssue is not None and t.framingIssue in issues:
            chosen.add(tip.id)
        if t.cutoutReason is not None and t.cutoutReason in reasons:
            chosen.add(tip.id)
    if not chosen:
        chosen.add(_fallback_tip(subs, luminance))
    ordered = [tip.id for tip in catalog if tip.id in chosen]
    return ordered[: config.retakeTips.maxTips]


def measure(config: LibraryConfig, work: AssetWork) -> None:
    """Fingerprint and code metrics on the working copy (before any verbalization)."""
    assert work.image is not None
    img = work.image
    q = config.quality
    work.asset.fingerprint.phash = phash(img)
    work.blur = blur_score(laplacian_variance(img), q)
    work.exposure, work.exposure_flags, work.luminance = exposure(img, q)
    work.resolution = resolution_score(work.original_size or img.size, q)
    c = config.colors
    work.asset.dominantColors = dominant_colors(
        img,
        k=c.k,
        iterations=c.iterations,
        sample_long_edge=c.sampleLongEdge,
        merge_delta_e=c.mergeDeltaE,
    )


def finalize_quality(config: LibraryConfig, work: AssetWork) -> Quality:
    """T048: framing from the cutout and the model, weighted score, band and tips."""
    q = config.quality
    asset = work.asset
    subs = {
        "blur": work.blur,
        "exposure": work.exposure,
        "resolution": work.resolution,
        "framing": framing_score(q, work.framing_model, asset.cutout),
    }
    score = combine(q, subs)
    band = q.band(score)
    tips = select_tips(
        config,
        band=band,
        subs=subs,
        exposure_flags=work.exposure_flags,
        framing_issues=work.framing_issues,
        cutout_reasons=asset.cutout.reasons,
        model_tips=work.model_tips,
        luminance=work.luminance,
    )
    asset.quality = Quality(
        score=score,
        band=band,  # type: ignore[arg-type]
        blur=subs["blur"],
        exposure=subs["exposure"],
        resolution=subs["resolution"],
        framing=subs["framing"],
        retakeTipIds=tips,
    )
    return asset.quality
