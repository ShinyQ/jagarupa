"""Layout checks of the composed asset (feature 007, final stage): GRD-LAY-01 disclaimer size,
GRD-LAY-02 text contrast, GRD-LAY-03 logo safe margin, GRD-LAY-04 prices and discounts in OCR
equal the brief numbers. All skipped when the composed-asset layout record is empty."""

from __future__ import annotations

import re

from app.guardian.checks.base import (
    Box,
    CheckContext,
    CheckFn,
    CheckOutcome,
    Params,
    clamp_box,
    outcome,
)
from app.guardian.checks.code._img import union_box
from app.guardian.checks.code.ocr import group_lines

_TEXT_ROLES_EXCLUDED = {"logo", "halal_mark"}
_MULTIPLIERS = {"rb": 1_000, "ribu": 1_000, "k": 1_000, "jt": 1_000_000, "juta": 1_000_000}
_NUMBER = re.compile(
    r"(?<![\w.,])(rp\.?)?\s*(\d+(?:[.,]\d+)*)\s*(ribu|rb|k|juta|jt|%)?(?![\w%])",
    re.IGNORECASE,
)
_THOUSANDS = re.compile(r"\d{1,3}(?:[.,]\d{3})+")


def _parse_number(num: str, suffix: str) -> int | None:
    mult = _MULTIPLIERS.get(suffix, 1)
    try:
        if _THOUSANDS.fullmatch(num) and mult == 1:
            return int(re.sub(r"[.,]", "", num))
        if re.fullmatch(r"\d+", num):
            return int(num) * mult
        if re.fullmatch(r"\d+[.,]\d{1,2}", num):
            return int(round(float(num.replace(",", ".")) * mult))
        return int(re.sub(r"[.,]", "", num)) * mult
    except ValueError:
        return None


def parse_numbers(text: str) -> list[int]:
    """Prices and percents in a text: `Rp 25.000`, `Rp25rb`, `25rb`, `1,5jt`, `20%`."""
    values: list[int] = []
    for match in _NUMBER.finditer(text):
        currency, num, suffix = match.group(1), match.group(2), (match.group(3) or "").lower()
        if not currency and not suffix:
            continue
        value = _parse_number(num, suffix)
        if value is not None:
            values.append(value)
    return values


def disclaimer_size(cx: CheckContext, params: Params) -> CheckOutcome:
    if not cx.layout:
        return outcome("GRD-LAY-01", "skipped")
    boxes = [b for b in cx.layout if b.role in ("disclaimer", "footer") and b.fontPx is not None]
    if not boxes:
        return outcome("GRD-LAY-01", "skipped")
    smallest = min(boxes, key=lambda b: float(b.fontPx or 0))
    font = float(smallest.fontPx or 0)
    min_px = float(params.get("minFontPx", 16))
    failed = font < min_px
    return outcome(
        "GRD-LAY-01",
        "fail" if failed else "pass",
        metrics={"fontPx": round(font, 4)},
        params={"fontPx": round(font, 1), "minPx": round(min_px, 1)},
        region=clamp_box(smallest.box) if failed else None,
    )


def text_contrast(cx: CheckContext, params: Params) -> CheckOutcome:
    if not cx.layout:
        return outcome("GRD-LAY-02", "skipped")
    boxes = [b for b in cx.layout if b.role not in _TEXT_ROLES_EXCLUDED and b.contrast is not None]
    if not boxes:
        return outcome("GRD-LAY-02", "skipped")
    minimum = float(params.get("minContrast", 4.5))
    low = [b for b in boxes if float(b.contrast or 0) < minimum]
    worst = min(boxes, key=lambda b: float(b.contrast or 0))
    return outcome(
        "GRD-LAY-02",
        "fail" if low else "pass",
        metrics={"minContrast": round(float(worst.contrast or 0), 4), "lowBoxes": float(len(low))},
        params={"contrast": round(float(worst.contrast or 0), 1)},
        region=union_box([b.box for b in low]) if low else None,
    )


def logo_margin(cx: CheckContext, params: Params) -> CheckOutcome:
    if not cx.layout:
        return outcome("GRD-LAY-03", "skipped")
    logo: Box | None = cx.logo_box
    if logo is None:
        logo = next((b.box for b in cx.layout if b.role == "logo"), None)
    if logo is None:
        return outcome("GRD-LAY-03", "skipped")
    margin = float(params.get("safeMargin", 0.03))
    x, y, w, h = logo
    gap = min(x, y, 1.0 - (x + w), 1.0 - (y + h))
    failed = gap < margin - 1e-6
    return outcome(
        "GRD-LAY-03",
        "fail" if failed else "pass",
        metrics={"logoEdgeGap": round(gap, 4)},
        region=clamp_box(logo) if failed else None,
    )


def brief_numbers(cx: CheckContext, params: Params) -> CheckOutcome:
    if not cx.layout:
        return outcome("GRD-LAY-04", "skipped")
    if cx.ocr is None:
        return outcome("GRD-LAY-04", "unavailable")
    allowed = {int(n) for n in cx.brief_numbers}
    min_conf = float(cx.ocr_params.get("minConfidence", 0.5))
    words = [w for w in cx.ocr if w.confidence >= min_conf]
    found: list[int] = []
    bad_boxes: list[Box] = []
    mismatches = 0
    for line in group_lines(words):
        values = parse_numbers(" ".join(w.text for w in line))
        found.extend(values)
        wrong = [v for v in values if v not in allowed]
        if wrong:
            mismatches += len(wrong)
            box = union_box([w.box for w in line])
            if box is not None:
                bad_boxes.append(box)
    failed = mismatches > int(params.get("maxMismatches", 0))
    return outcome(
        "GRD-LAY-04",
        "fail" if failed else "pass",
        metrics={"numbers": float(len(found)), "mismatches": float(mismatches)},
        region=union_box(bad_boxes) if failed else None,
    )


CHECKS: dict[str, CheckFn] = {
    "GRD-LAY-01": disclaimer_size,
    "GRD-LAY-02": text_contrast,
    "GRD-LAY-03": logo_margin,
    "GRD-LAY-04": brief_numbers,
}
