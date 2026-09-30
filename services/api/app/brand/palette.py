"""Palette extraction in code (research R4, FR-013, FR-014).

Foreground-weighted sampling (logo 0.6, product cutouts 0.4, or products 1.0 without a logo) at
256 px, exclusion of near white and near black unless they are a large share of the logo, Pillow
k-means (8 colors), greedy CIELAB merge below CIEDE2000 10, ranking by `area * (0.5 + chroma/100)`,
derived neutrals from the primary hue and a code-rendered swatch strip with index labels.
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from app.brand.color import (
    ciede2000,
    lab_array_to_rgb,
    lab_to_hex,
    lab_to_lch,
    lch_to_lab,
    rgb_array_to_lab,
    rgb_to_hex,
)

ALGO = "kmeans8-lab-de10-v1"
SAMPLE_EDGE = 256
SAMPLE_SIZE = 24000
MERGE_DE = 10.0
MAX_CANDIDATES = 8
LOGO_WEIGHT = 0.6
EXTREME_KEEP_SHARE = 0.25


@dataclass
class Source:
    image: Image.Image
    mask: Image.Image | None
    origin: str  # "logo" or "product"


@dataclass
class PaletteResult:
    candidates: list[dict[str, Any]]
    derived: dict[str, str]
    degenerate: bool
    swatch_png: bytes = b""
    labels: dict[str, str] = field(default_factory=dict)

    def hex_for(self, ref: str) -> str | None:
        if ref.startswith("c") and ref[1:].isdigit():
            idx = int(ref[1:])
            for cand in self.candidates:
                if cand["index"] == idx:
                    return cand["hex"]
            return None
        return self.derived.get(ref)


def _pixels(source: Source) -> np.ndarray:
    img = source.image.convert("RGB")
    img.thumbnail((SAMPLE_EDGE, SAMPLE_EDGE), Image.Resampling.BILINEAR)
    rgb = np.asarray(img, dtype=np.uint8).reshape(-1, 3)
    if source.mask is not None:
        mask = source.mask.convert("L").resize(img.size, Image.Resampling.BILINEAR)
        keep = np.asarray(mask, dtype=np.uint8).reshape(-1) >= 128
        if keep.sum() >= 64:
            rgb = rgb[keep]
    return rgb


def _sample(sources: list[Source], rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Weighted pixel sample and a parallel array of origin flags (1 logo, 0 product)."""
    logos = [s for s in sources if s.origin == "logo"]
    products = [s for s in sources if s.origin != "logo"]
    shares: list[tuple[Source, float]] = []
    if logos and products:
        shares += [(s, LOGO_WEIGHT / len(logos)) for s in logos]
        shares += [(s, (1 - LOGO_WEIGHT) / len(products)) for s in products]
    else:
        group = logos or products
        shares += [(s, 1.0 / len(group)) for s in group]
    chunks, flags = [], []
    for source, share in shares:
        px = _pixels(source)
        if len(px) == 0:
            continue
        n = max(1, int(SAMPLE_SIZE * share))
        chunks.append(px[rng.integers(0, len(px), n)])
        flags.append(np.full(n, 1 if source.origin == "logo" else 0, dtype=np.uint8))
    if not chunks:
        return np.zeros((0, 3), dtype=np.uint8), np.zeros(0, dtype=np.uint8)
    return np.concatenate(chunks), np.concatenate(flags)


def _exclude_extremes(px: np.ndarray, flags: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    lab = rgb_array_to_lab(px.astype(np.float64))
    light = lab[:, 0]
    extreme = (light > 95) | (light < 8)
    logo = flags == 1
    keep = ~extreme
    if logo.any():
        for band in (light > 95, light < 8):
            if (band & logo).sum() / logo.sum() >= EXTREME_KEEP_SHARE:
                keep |= band
    if keep.sum() < 64:
        return px, flags
    return px[keep], flags[keep]


def _kmeans(px: np.ndarray) -> list[tuple[np.ndarray, np.ndarray]]:
    """Pillow k-means: list of (rgb center, member mask)."""
    img = Image.fromarray(px.reshape(-1, 1, 3), "RGB")
    quant = img.quantize(colors=MAX_CANDIDATES, kmeans=4, method=Image.Quantize.MEDIANCUT)
    labels = np.asarray(quant, dtype=np.int32).reshape(-1)
    palette = np.array(quant.getpalette()[: 3 * MAX_CANDIDATES], dtype=np.float64).reshape(-1, 3)
    out = []
    for idx in np.unique(labels):
        members = labels == idx
        center = px[members].astype(np.float64).mean(axis=0) if members.any() else palette[idx]
        out.append((center, members))
    return out


def _clusters(px: np.ndarray, flags: np.ndarray) -> list[dict[str, Any]]:
    total = len(px)
    clusters = []
    for center, members in _kmeans(px):
        count = int(members.sum())
        if count == 0:
            continue
        logo_share = float(flags[members].mean())
        clusters.append(
            {
                "lab": rgb_array_to_lab(center),
                "area": count / total,
                "logo": logo_share * count,
                "product": (1 - logo_share) * count,
            }
        )
    merged = True
    while merged:
        merged = False
        clusters.sort(key=lambda c: -c["area"])
        for i in range(len(clusters)):
            for j in range(i + 1, len(clusters)):
                a, b = clusters[i], clusters[j]
                if ciede2000(a["lab"], b["lab"]) < MERGE_DE:
                    w = a["area"] + b["area"]
                    a["lab"] = (a["lab"] * a["area"] + b["lab"] * b["area"]) / w
                    a["area"] = w
                    a["logo"] += b["logo"]
                    a["product"] += b["product"]
                    clusters.pop(j)
                    merged = True
                    break
            if merged:
                break
    return clusters


def _origin(cluster: dict[str, Any], has_logo: bool) -> str:
    if not has_logo:
        return "product"
    total = cluster["logo"] + cluster["product"]
    logo = cluster["logo"] / total if total else 0
    if 0.2 <= logo <= 0.8:
        return "both"
    return "logo" if logo > 0.8 else "product"


def _rank(cluster: dict[str, Any]) -> float:
    chroma = float(np.hypot(cluster["lab"][1], cluster["lab"][2]))
    return cluster["area"] * (0.5 + chroma / 100)


def derive(primary_hex: str) -> dict[str, str]:
    from app.brand.color import hex_to_lab

    light, chroma, hue = lab_to_lch(hex_to_lab(primary_hex))
    return {
        "neutral_dark": lab_to_hex(lch_to_lab(18, 6, hue)),
        "neutral_light": lab_to_hex(lch_to_lab(96, 4, hue)),
        "derived_tint": lab_to_hex(lch_to_lab(min(light + 30, 92), chroma * 0.4, hue)),
        "derived_accent": lab_to_hex(
            lch_to_lab(max(35, min(light, 65)), min(max(chroma, 30), 60), (hue + 180) % 360)
        ),
    }


def swatch_strip(candidates: list[dict[str, Any]], derived: dict[str, str]) -> bytes:
    entries = [(f"c{c['index']}", c["hex"]) for c in candidates] + list(derived.items())
    cell, label_h = 96, 28
    img = Image.new("RGB", (cell * len(entries), cell + label_h), "#FFFFFF")
    draw = ImageDraw.Draw(img)
    for n, (ref, value) in enumerate(entries):
        x = n * cell
        draw.rectangle([x, 0, x + cell - 1, cell - 1], fill=value)
        draw.text((x + 6, cell + 6), ref, fill="#000000")
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


def extract(sources: list[Source], *, fallback_hexes: list[str] | None = None) -> PaletteResult:
    rng = np.random.default_rng(0)
    px, flags = _sample(sources, rng)
    has_logo = any(s.origin == "logo" for s in sources)
    clusters: list[dict[str, Any]] = []
    if len(px) >= 64:
        px, flags = _exclude_extremes(px, flags)
        clusters = _clusters(px, flags)
    if not clusters and fallback_hexes:
        from app.brand.color import hex_to_lab

        share = 1 / len(fallback_hexes)
        clusters = [
            {"lab": np.array(hex_to_lab(h)), "area": share, "logo": 0.0, "product": 1.0}
            for h in fallback_hexes
        ]
    clusters.sort(key=_rank, reverse=True)
    candidates = []
    for index, cluster in enumerate(clusters[:MAX_CANDIDATES]):
        rgb = lab_array_to_rgb(np.asarray(cluster["lab"]))
        candidates.append(
            {
                "index": index,
                "hex": rgb_to_hex(rgb),
                "areaShare": round(float(min(1.0, cluster["area"])), 4),
                "from": _origin(cluster, has_logo),
            }
        )
    if not candidates:
        candidates = [{"index": 0, "hex": "#6B4F3A", "areaShare": 1.0, "from": "product"}]
    derived = derive(candidates[0]["hex"])
    result = PaletteResult(candidates=candidates, derived=derived, degenerate=len(candidates) < 3)
    result.swatch_png = swatch_strip(candidates, derived)
    return result
