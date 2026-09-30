"""CH-025 listing image count and duplicates, CH-026 variant colour (delta E; the colour name part
is delegated to vision)."""

from __future__ import annotations

import numpy as np

from app.channels.checks._base import (
    Env,
    Outcome,
    failed,
    fmt,
    missing,
    passed,
    product_mask_array,
    rgb,
    srgb_to_lab,
)

# Platforms whose listings are recommended to carry at least `minCountTts` images.
TTS_PLATFORMS = frozenset({"tokopedia_tiktok_shop"})


def listing_count(env: Env) -> int:
    s = env.subject
    return s.listing_count if s.listing_count is not None else len(s.listing_hashes) + 1


def ch025(env: Env) -> Outcome:
    s, p = env.subject, env.pack
    count = listing_count(env)
    if p.maxCount and count > p.maxCount:
        return failed(f"<= {p.maxCount} images", f"{count} images", kind="max_count")
    min_tts = int(env.params["minCountTts"])
    if p.platform in TTS_PLATFORMS and count < min_tts:
        return failed(f">= {min_tts} images", f"{count} images", kind="min_count")
    if s.listing_hashes:
        pixels = rgb(s)
        if pixels is None:
            return missing("input_missing")
        import imagehash
        from PIL import Image

        own = imagehash.phash(Image.fromarray(pixels))
        limit = int(env.params["dupHashDistance"])
        for other in s.listing_hashes:
            try:
                distance = own - imagehash.hex_to_hash(other)
            except ValueError:
                continue
            if distance <= limit:
                return failed(f"hash distance > {limit}", f"distance {distance}", kind="duplicate")
    return passed(f"<= {p.maxCount or count} images, no duplicates", f"{count} images")


def hex_lab(value: str) -> np.ndarray:
    v = value.lstrip("#")
    rgb_px = np.array([[int(v[i : i + 2], 16) for i in (0, 2, 4)]], dtype=np.uint8)
    return srgb_to_lab(rgb_px)[0]


def dominant_lab(pixels: np.ndarray, mask: np.ndarray) -> np.ndarray | None:
    """Lab centre of the largest of three k-means clusters of the product pixels."""
    import cv2

    samples = pixels[mask]
    if len(samples) < 16:
        return None
    step = max(1, len(samples) // 20000)
    lab = srgb_to_lab(samples[::step]).astype(np.float32)
    k = min(3, len(lab))
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1.0)
    cv2.setRNGSeed(7)
    _, labels, centres = cv2.kmeans(lab, k, None, criteria, 3, cv2.KMEANS_PP_CENTERS)
    counts = np.bincount(labels.ravel(), minlength=k)
    return centres[int(counts.argmax())].astype(np.float64)


def ch026(env: Env) -> Outcome:
    s = env.subject
    if not s.variant_hex:
        return missing("input_missing")
    pixels, mask = rgb(s), product_mask_array(s)
    if pixels is None or mask is None:
        return missing("input_missing")
    centre = dominant_lab(pixels, mask)
    if centre is None:
        return missing("input_missing")
    limit = float(env.params["maxDeltaE"])
    delta = float(np.linalg.norm(centre - hex_lab(s.variant_hex)))
    expected, actual = f"delta E <= {fmt(limit)} vs {s.variant_hex}", f"delta E {delta:.1f}"
    if delta > limit:
        return failed(expected, actual)
    return passed(expected, actual)


EVALUATORS = {"CH-025": ch025, "CH-026": ch026}
