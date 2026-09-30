"""Series check metrics (feature 014, research R13): code only, no model calls."""

from __future__ import annotations

import io
from dataclasses import dataclass
from itertools import combinations

import numpy as np
from PIL import Image

from app.brand.color import ciede2000
from app.library.pipeline.metrics import _kmeans, phash, phash_distance, srgb_to_lab

THUMB_EDGE = 256
DOMINANT_K = 5
KMEANS_ITERATIONS = 10
KMEANS_SEED = 7
MAX_NEAR_DUPLICATES = 50


@dataclass(frozen=True)
class ImageStats:
    item_id: str
    preset_id: str | None
    dominant_lab: list[tuple[float, float, float]]
    mean_l: float
    std_l: float
    phash: str
    embedding: list[float] | None = None


def image_stats(
    item_id: str,
    image_bytes: bytes,
    preset_id: str | None,
    embedding: list[float] | None = None,
    phash_hex: str | None = None,
) -> ImageStats:
    """Decode an image and compute its look statistics on a 256 px thumbnail."""
    with Image.open(io.BytesIO(image_bytes)) as src:
        img = src.convert("RGB")
    hash_hex = phash_hex or phash(img)
    thumb = img.copy()
    thumb.thumbnail((THUMB_EDGE, THUMB_EDGE), Image.Resampling.BILINEAR)
    rgb = np.asarray(thumb, dtype=np.float64).reshape(-1, 3) / 255.0
    lab = srgb_to_lab(rgb)
    k = min(DOMINANT_K, len(np.unique(rgb, axis=0)))
    labels = _kmeans(lab, k, KMEANS_ITERATIONS, seed=KMEANS_SEED)
    clusters = [(int((labels == j).sum()), lab[labels == j].mean(0)) for j in np.unique(labels)]
    clusters.sort(key=lambda c: (-c[0], tuple(c[1])))
    dominant = [(float(c[0]), float(c[1]), float(c[2])) for _, c in clusters[:DOMINANT_K]]
    return ImageStats(
        item_id=item_id,
        preset_id=preset_id,
        dominant_lab=dominant,
        mean_l=float(lab[:, 0].mean()),
        std_l=float(lab[:, 0].std()),
        phash=hash_hex,
        embedding=list(embedding) if embedding is not None else None,
    )


def _directed_min_mean(
    a: list[tuple[float, float, float]], b: list[tuple[float, float, float]]
) -> float:
    return sum(min(ciede2000(ca, cb) for cb in b) for ca in a) / len(a)


def _pair_palette_distance(a: ImageStats, b: ImageStats) -> float:
    """Symmetrized mean nearest-color CIEDE2000 between two dominant palettes."""
    if not a.dominant_lab or not b.dominant_lab:
        return 0.0
    forward = _directed_min_mean(a.dominant_lab, b.dominant_lab)
    backward = _directed_min_mean(b.dominant_lab, a.dominant_lab)
    return (forward + backward) / 2


def palette_spread(stats: list[ImageStats]) -> float:
    """Mean over item pairs of the symmetrized mean nearest-color CIEDE2000; 0 for < 2 items."""
    pairs = list(combinations(stats, 2))
    if not pairs:
        return 0.0
    return sum(_pair_palette_distance(a, b) for a, b in pairs) / len(pairs)


def brightness_spread(stats: list[ImageStats]) -> float:
    """Population std of mean L*."""
    if not stats:
        return 0.0
    return float(np.std([s.mean_l for s in stats]))


def contrast_spread(stats: list[ImageStats]) -> float:
    """Population std of the L* std (contrast)."""
    if not stats:
        return 0.0
    return float(np.std([s.std_l for s in stats]))


def preset_match(stats: list[ImageStats], series_preset: str) -> float:
    """Share of items that use the series preset."""
    if not stats:
        return 0.0
    return sum(1 for s in stats if s.preset_id == series_preset) / len(stats)


def cosine(a: list[float], b: list[float]) -> float:
    va, vb = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    if denom == 0 or va.shape != vb.shape:
        return 0.0
    return max(-1.0, min(1.0, float(va @ vb) / denom))


def near_duplicates(
    stats: list[ImageStats], cosine_min: float = 0.92, phash_max: int = 10
) -> list[dict]:
    """Near-duplicate pairs: pHash within `phash_max` and, when both embeddings exist,
    cosine at least `cosine_min`. Sorted by (itemA, itemB), at most 50."""
    out: list[dict] = []
    for x, y in combinations(stats, 2):
        a, b = (x, y) if x.item_id <= y.item_id else (y, x)
        distance = phash_distance(a.phash, b.phash)
        if distance > phash_max:
            continue
        sim: float | None = None
        if a.embedding is not None and b.embedding is not None:
            sim = cosine(a.embedding, b.embedding)
            if sim < cosine_min:
                continue
        out.append(
            {
                "itemA": a.item_id,
                "itemB": b.item_id,
                "cosine": round(sim, 4) if sim is not None else None,
                "phashDistance": distance,
            }
        )
    out.sort(key=lambda d: (d["itemA"], d["itemB"]))
    return out[:MAX_NEAR_DUPLICATES]


def score(metrics: dict, weights: dict, caps: dict) -> int:
    """100 minus weighted normalized penalties, clamped to 0..100."""

    def capped(value: float, cap: float) -> float:
        return 1.0 if cap <= 0 else min(1.0, max(0.0, value / cap))

    penalties = {
        "preset": 1.0 - float(metrics["presetMatch"]),
        "palette": capped(float(metrics["paletteSpreadDeltaE"]), float(caps["paletteDeltaE"])),
        "brightness": capped(float(metrics["brightnessSpread"]), float(caps["brightness"])),
        "contrast": capped(float(metrics["contrastSpread"]), float(caps["contrast"])),
    }
    total = sum(float(weights[key]) * penalty for key, penalty in penalties.items())
    return max(0, min(100, int(round(100 * (1 - total)))))


def series_check(
    stats: list[ImageStats], series_preset: str, config: dict, computed_at: str
) -> dict:
    """Series check v1 payload (contracts/planner/series-check.v1.schema.json)."""
    target = int(config["target"])
    if len(stats) < int(config["minItems"]):
        return {
            "status": "not_enough_items",
            "target": target,
            "itemsIncluded": len(stats),
            "score": None,
            "metrics": {
                "presetMatch": None,
                "paletteSpreadDeltaE": None,
                "brightnessSpread": None,
                "contrastSpread": None,
                "embeddingAvailable": False,
            },
            "nearDuplicates": [],
            "computedAt": computed_at,
        }
    metrics = {
        "presetMatch": round(preset_match(stats, series_preset), 2),
        "paletteSpreadDeltaE": round(palette_spread(stats), 2),
        "brightnessSpread": round(brightness_spread(stats), 2),
        "contrastSpread": round(contrast_spread(stats), 2),
    }
    value = score(metrics, config["weights"], config["caps"])
    dup_cfg = config.get("nearDuplicate", {})
    duplicates = near_duplicates(
        stats,
        cosine_min=float(dup_cfg.get("cosineMin", 0.92)),
        phash_max=int(dup_cfg.get("phashMax", 10)),
    )
    return {
        "status": "seragam" if value >= target else "kurang_seragam",
        "target": target,
        "itemsIncluded": len(stats),
        "score": value,
        "metrics": {
            **metrics,
            "embeddingAvailable": all(s.embedding is not None for s in stats),
        },
        "nearDuplicates": duplicates,
        "computedAt": computed_at,
    }
