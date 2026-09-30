"""Calibrate library thresholds on a labeled validation set (T042, FR-015, research R4/R8/R9).

Runs offline without Azure: only code metrics (blur, exposure, resolution, pHash) and product
name similarity are computed; image-vector thresholds (`imageCosMin`, `imageCosJoin`,
`imageCosAlone`) are printed unchanged because they need Vision vectors. With `--segment` the
local rembg model (weights under `U2NET_HOME`, see `scripts/fetch_segmenter_models.py`) is run to
check the cutout rules against the labels.

Input: `services/api/seed/library/validation/` with images and a `labels.json` shaped like
`labels.example.json` (see the README there). Output: agreement numbers on stderr-free stdout
and a YAML snippet with suggested values for `config/library.yaml`. Record the chosen values in
the config and bump its `version`.

Usage: `uv run python -m scripts.calibrate_library [--dir DIR] [--labels FILE] [--segment]`.
"""

from __future__ import annotations

import argparse
import asyncio
import itertools
import json
import statistics
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SERVICE_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = SERVICE_ROOT / "seed" / "library" / "validation"
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}


@dataclass
class Sample:
    file: str
    label: dict[str, Any]
    variance: float = 0.0
    blur: int = 0
    exposure: int = 0
    flags: list[str] = field(default_factory=list)
    resolution: int = 0
    score: int = 0
    phash: str = ""
    cutout_reasons: list[str] | None = None


def load_labels(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    images = data.get("images", [])
    if not isinstance(images, list):
        raise SystemExit("labels.images must be a list")
    return images


def measure(directory: Path, labels: list[dict[str, Any]]) -> list[Sample]:
    from app.library.config import load_library_config
    from app.library.pipeline import metrics
    from app.library.pipeline.normalize import decode, resized

    config = load_library_config(str(SERVICE_ROOT / "config" / "library.yaml"))
    q = config.quality
    samples: list[Sample] = []
    for label in labels:
        path = directory / label["file"]
        if not path.is_file() or path.suffix.lower() not in IMAGE_SUFFIXES:
            print(f"skip {label['file']}: missing or unsupported", file=sys.stderr)
            continue
        img, size = decode(path.read_bytes())
        working = resized(img, config.images.workingLongEdge)
        s = Sample(file=label["file"], label=label)
        s.variance = metrics.laplacian_variance(working)
        s.blur = metrics.blur_score(s.variance, q)
        s.exposure, s.flags, _ = metrics.exposure(working, q)
        s.resolution = metrics.resolution_score(size, q)
        framing = int(label.get("framing", q.framingDefault))
        s.score = metrics.combine(
            q,
            {
                "blur": s.blur,
                "exposure": s.exposure,
                "resolution": s.resolution,
                "framing": framing,
            },
        )
        s.phash = metrics.phash(working)
        samples.append(s)
    return samples


def suggest_bands(samples: list[Sample], current: dict[str, int]) -> tuple[dict[str, int], float]:
    labeled = [s for s in samples if s.label.get("band") in ("good", "fair", "poor")]
    if not labeled:
        return current, float("nan")

    def band(score: int, fair: int, good: int) -> str:
        return "good" if score >= good else "fair" if score >= fair else "poor"

    best_key = (-1.0, float("-inf"))
    best = (current["fair"], current["good"])
    for fair in range(30, 71):
        for good in range(fair + 5, 91):
            hits = sum(1 for s in labeled if band(s.score, fair, good) == s.label["band"])
            # Highest accuracy first; among ties, the pair closest to the current values.
            key = (hits / len(labeled), -abs(fair - current["fair"]) - abs(good - current["good"]))
            if key > best_key:
                best_key, best = key, (fair, good)
    best_acc = best_key[0]
    return {"good": best[1], "fair": best[0]}, best_acc


def suggest_blur(samples: list[Sample], lo: float, hi: float) -> tuple[float, float]:
    blurry = [s.variance for s in samples if "RT-BLUR" in s.label.get("tips", [])]
    sharp = [s.variance for s in samples if s.label.get("band") == "good"]
    new_lo = round(max(blurry), 1) if blurry else lo
    new_hi = round(statistics.median(sharp), 1) if sharp else hi
    if new_hi <= new_lo:
        new_hi = round(new_lo * 4, 1)
    return new_lo, new_hi


def suggest_phash(samples: list[Sample], current: tuple[int, int]) -> tuple[int, int, str]:
    from app.library.pipeline.metrics import phash_distance

    dup, other = [], []
    for a, b in itertools.combinations(samples, 2):
        d = phash_distance(a.phash, b.phash)
        same = a.label.get("duplicateOf") == b.file or b.label.get("duplicateOf") == a.file
        (dup if same else other).append(d)
    if not dup:
        return current[0], current[1], "no labeled duplicate pairs"
    worst_dup = max(dup)
    closest_other = min(other) if other else 64
    phash_max = min(max(worst_dup, 1), max(0, closest_other - 1)) if other else worst_dup
    phash_only = min(phash_max, max(0, closest_other - 3))
    note = f"duplicate pairs max {worst_dup}, closest non-duplicate {closest_other}"
    return phash_max, phash_only, note


def suggest_name_similarity(samples: list[Sample], current: float) -> tuple[float, str]:
    from rapidfuzz import fuzz

    named = [s for s in samples if s.label.get("sku") and s.label.get("productName")]
    same, diff = [], []
    for a, b in itertools.combinations(named, 2):
        sim = fuzz.token_set_ratio(a.label["productName"].lower(), b.label["productName"].lower())
        (same if a.label["sku"] == b.label["sku"] else diff).append(sim / 100.0)
    if not same:
        return current, "no labeled same-product pairs"
    low_same = min(same)
    high_diff = max(diff) if diff else 0.0
    value = round((low_same + high_diff) / 2, 2) if high_diff < low_same else round(low_same, 2)
    return value, f"same-product min {low_same:.2f}, other-product max {high_diff:.2f}"


def check_cutouts(samples: list[Sample], directory: Path) -> str:
    from app.core.config import get_settings
    from app.library.ai.segmenter import RembgSegmenter
    from app.library.config import load_library_config
    from app.library.pipeline.normalize import decode, resized
    from app.library.pipeline.segment import check_mask

    config = load_library_config(str(SERVICE_ROOT / "config" / "library.yaml"))
    settings = get_settings()
    segmenter = RembgSegmenter(settings.segmenter_model or config.segmenter.model)
    agree = total = 0

    async def run() -> None:
        nonlocal agree, total
        for s in samples:
            if "cutoutOk" not in s.label:
                continue
            img, _ = decode((directory / s.file).read_bytes())
            mask = await segmenter.mask(resized(img, config.images.workingLongEdge).convert("RGB"))
            _, _, reasons = check_mask(mask, config.cutout)
            s.cutout_reasons = reasons
            total += 1
            agree += int((not reasons) == bool(s.label["cutoutOk"]))

    asyncio.run(run())
    return f"cutout rule agreement {agree}/{total}" if total else "no cutout labels"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Suggest library thresholds from labels")
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--labels", type=Path, default=None)
    parser.add_argument("--segment", action="store_true", help="also run the local segmenter")
    args = parser.parse_args(argv)
    sys.path.insert(0, str(SERVICE_ROOT))

    from app.library.config import load_library_config

    config = load_library_config(str(SERVICE_ROOT / "config" / "library.yaml"))
    labels_path = args.labels or args.dir / "labels.json"
    if not labels_path.is_file():
        print(f"no labels file at {labels_path}; copy labels.example.json to labels.json")
        return 1
    samples = measure(args.dir, load_labels(labels_path))
    if not samples:
        print("no images measured")
        return 1

    q, d, c = config.quality, config.duplicates, config.clusters
    bands, accuracy = suggest_bands(samples, dict(q.bands))
    blur_lo, blur_hi = suggest_blur(samples, q.blurVarianceMin, q.blurVarianceMax)
    phash_max, phash_only, phash_note = suggest_phash(samples, (d.phashMax, d.phashOnlyMax))
    name_sim, name_note = suggest_name_similarity(samples, c.nameSimMin)
    cutout_note = check_cutouts(samples, args.dir) if args.segment else "cutouts not checked"

    print(f"# measured {len(samples)} images")
    for s in samples:
        print(
            f"#  {s.file}: score {s.score} (blur {s.blur} var {s.variance:.0f}, exposure "
            f"{s.exposure} {','.join(s.flags) or '-'}, resolution {s.resolution}) "
            f"label {s.label.get('band', '-')}"
        )
    print(f"# band accuracy with suggestion: {accuracy:.2f}")
    print(f"# pHash: {phash_note}")
    print(f"# names: {name_note}")
    print(f"# {cutout_note}")
    print(f"# suggested for config/library.yaml (current version {config.version}; bump it)")
    print("quality:")
    print(f"  bands: {{good: {bands['good']}, fair: {bands['fair']}}}")
    print(f"  blurVarianceMin: {blur_lo}")
    print(f"  blurVarianceMax: {blur_hi}")
    print("duplicates:")
    print(f"  phashMax: {phash_max}")
    print(f"  imageCosMin: {d.imageCosMin}  # unchanged: needs Vision vectors")
    print(f"  phashOnlyMax: {phash_only}")
    print(f"  knn: {d.knn}")
    print("clusters:")
    print(f"  imageCosJoin: {c.imageCosJoin}  # unchanged: needs Vision vectors")
    print(f"  nameSimMin: {name_sim}")
    print(f"  imageCosAlone: {c.imageCosAlone}  # unchanged: needs Vision vectors")
    print(f"  knn: {c.knn}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
