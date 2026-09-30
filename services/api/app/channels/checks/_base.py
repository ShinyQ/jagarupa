"""Shared plumbing of the CH evaluators: the evaluation environment, outcomes and pixel, box and
text helpers. Evaluators return an `Outcome` for their code part; `checks.evaluate` turns it into a
`channel-check.v1` result (severity, message key, fix route, vision delegation)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import TYPE_CHECKING, Any

import numpy as np

if TYPE_CHECKING:
    from PIL import Image

    from app.channels.catalog import Catalog
    from app.channels.checks.subject import CheckSubject
    from app.channels.models import ChannelPack, CheckDef

Box = list[float]

# Layout roles that carry text drawn by the Composer (composed-asset.v1 layout roles).
TEXT_ROLES = frozenset(
    {
        "headline",
        "subhead",
        "price",
        "cta",
        "footer",
        "disclaimer",
        "badge",
        "registration",
        "ai_label",
        "other",
    }
)
# Layout roles drawn on top of the photo (everything except the product itself).
NON_OVERLAY_ROLES = frozenset({"product"})
_GRID = 256  # raster resolution of the long edge for box unions


@dataclass(frozen=True)
class Env:
    catalog: Catalog
    pack: ChannelPack
    check: CheckDef
    subject: CheckSubject

    @property
    def params(self) -> dict[str, Any]:
        return self.check.params


@dataclass(frozen=True)
class Outcome:
    status: str  # pass | fail | not_applicable | not_evaluated | delegated
    reason: str | None = None
    expected: str | None = None
    actual: str | None = None
    region: Box | None = None
    params: dict[str, str | int | float | bool] | None = None


def passed(expected: str | None = None, actual: str | None = None) -> Outcome:
    return Outcome("pass", expected=expected, actual=actual)


def failed(
    expected: str | None = None,
    actual: str | None = None,
    region: Box | None = None,
    **params: str | int | float | bool,
) -> Outcome:
    return Outcome("fail", expected=expected, actual=actual, region=region, params=params or None)


def missing(reason: str) -> Outcome:
    return Outcome("not_evaluated", reason=reason)


def not_applicable(reason: str = "not_activated") -> Outcome:
    return Outcome("not_applicable", reason=reason)


def fmt(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


# Pixels ------------------------------------------------------------------------------------------


def rgb(subject: CheckSubject) -> np.ndarray | None:
    if subject.image is None:
        return None
    img = subject.image if subject.image.mode == "RGB" else subject.image.convert("RGB")
    return np.asarray(img, dtype=np.uint8)


def srgb_to_lab(pixels: np.ndarray) -> np.ndarray:
    """(..., 3) uint8 sRGB to CIE L*a*b* (D65)."""
    c = pixels.astype(np.float64) / 255.0
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    m = np.array(
        [
            [0.4124564, 0.3575761, 0.1804375],
            [0.2126729, 0.7151522, 0.0721750],
            [0.0193339, 0.1191920, 0.9503041],
        ]
    )
    xyz = lin @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > (6 / 29) ** 3, np.cbrt(xyz), xyz / (3 * (6 / 29) ** 2) + 4 / 29)
    lab = np.empty_like(f)
    lab[..., 0] = 116 * f[..., 1] - 16
    lab[..., 1] = 500 * (f[..., 0] - f[..., 1])
    lab[..., 2] = 200 * (f[..., 1] - f[..., 2])
    return lab


def product_mask_array(subject: CheckSubject) -> np.ndarray | None:
    """Boolean product mask at canvas size from the mask, else the product box, else None."""
    if subject.product_mask is not None:
        mask = subject.product_mask.convert("L")
        if mask.size != (subject.width, subject.height):
            from PIL import Image

            mask = mask.resize((subject.width, subject.height), Image.Resampling.NEAREST)
        return np.asarray(mask) >= 128
    if subject.product_box:
        return box_mask(subject.product_box, subject.width, subject.height)
    return None


def product_box(subject: CheckSubject) -> Box | None:
    if subject.product_box:
        return list(subject.product_box)
    if subject.product_mask is not None:
        mask = subject.product_mask.convert("L").point(lambda v: 255 if v >= 128 else 0)
        bbox = mask.getbbox()
        if bbox:
            w, h = mask.size
            return [bbox[0] / w, bbox[1] / h, (bbox[2] - bbox[0]) / w, (bbox[3] - bbox[1]) / h]
    return None


# Boxes -------------------------------------------------------------------------------------------


def clamp_box(box: Box) -> Box:
    x, y, w, h = (float(v) for v in box[:4])
    x0, y0 = min(max(x, 0.0), 1.0), min(max(y, 0.0), 1.0)
    x1, y1 = min(max(x + w, 0.0), 1.0), min(max(y + h, 0.0), 1.0)
    return [round(x0, 4), round(y0, 4), round(max(x1 - x0, 0.0), 4), round(max(y1 - y0, 0.0), 4)]


def box_mask(box: Box, width: int, height: int) -> np.ndarray:
    x, y, w, h = clamp_box(box)
    mask = np.zeros((height, width), dtype=bool)
    mask[round(y * height) : round((y + h) * height), round(x * width) : round((x + w) * width)] = (
        True
    )
    return mask


def union_box(boxes: list[Box]) -> Box | None:
    if not boxes:
        return None
    x0 = min(b[0] for b in boxes)
    y0 = min(b[1] for b in boxes)
    x1 = max(b[0] + b[2] for b in boxes)
    y1 = max(b[1] + b[3] for b in boxes)
    return clamp_box([x0, y0, x1 - x0, y1 - y0])


def coverage(boxes: list[Box], width: int, height: int, exclude: np.ndarray | None = None) -> float:
    """Fraction of the canvas covered by the union of `boxes`, minus `exclude` pixels."""
    if not boxes:
        return 0.0
    scale = _GRID / max(width, height)
    gw, gh = max(1, round(width * scale)), max(1, round(height * scale))
    grid = np.zeros((gh, gw), dtype=bool)
    for box in boxes:
        grid |= box_mask(box, gw, gh)
    if exclude is not None:
        from PIL import Image

        small = Image.fromarray(exclude.astype(np.uint8) * 255).resize(
            (gw, gh), Image.Resampling.NEAREST
        )
        grid &= ~(np.asarray(small) >= 128)
    return float(grid.mean())


def inside(box: Box, rect: Box, tol: float = 0.002) -> bool:
    x, y, w, h = box
    rx, ry, rw, rh = rect
    return x >= rx - tol and y >= ry - tol and x + w <= rx + rw + tol and y + h <= ry + rh + tol


def overlay_boxes(subject: CheckSubject, roles: frozenset[str] | None = None) -> list[dict]:
    items = []
    for item in subject.layout or []:
        role = item.get("role")
        if role in NON_OVERLAY_ROLES or not item.get("box"):
            continue
        if roles is None or role in roles:
            items.append(item)
    return items


def text_boxes(subject: CheckSubject) -> list[Box] | None:
    """Text boxes from OCR, else from the Composer layout; None when neither is known."""
    if subject.ocr is not None:
        return [clamp_box(line.box) for line in subject.ocr if line.text.strip()]
    if subject.layout is not None:
        return [clamp_box(i["box"]) for i in overlay_boxes(subject, TEXT_ROLES) if i.get("text")]
    return None


def text_lines(subject: CheckSubject) -> list[tuple[str, Box | None]] | None:
    """(text, box) from OCR, else from layout texts; None when neither is known."""
    if subject.ocr is not None:
        return [(line.text, clamp_box(line.box)) for line in subject.ocr if line.text.strip()]
    if subject.layout is not None:
        return [
            (str(i["text"]), clamp_box(i["box"]) if i.get("box") else None)
            for i in subject.layout
            if i.get("text")
        ]
    return None


@lru_cache(maxsize=256)
def term_pattern(term: str) -> re.Pattern[str]:
    """Case-insensitive match bounded by non-letters (so `rp` matches `Rp25.000`)."""
    body = r"\s+".join(re.escape(part) for part in term.strip().split())
    return re.compile(rf"(?<![^\W\d_]){body}(?![^\W\d_])", re.IGNORECASE)


def find_terms(
    lines: list[tuple[str, Box | None]], terms: list[str]
) -> tuple[str, Box | None] | None:
    for text, box in lines:
        for term in terms:
            if term.strip() and term_pattern(term).search(text):
                return term, box
    return None


def to_image(pixels: np.ndarray) -> Image.Image:
    from PIL import Image

    return Image.fromarray(pixels)
