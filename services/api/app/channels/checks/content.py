"""CH-010 contact info, CH-011 QR and barcodes, CH-012 other platform names, CH-013 fake badges,
CH-017 Google promo wording and CH-024 text language. Lexicons and patterns come from the catalog
`params`; the vision parts of CH-012 and CH-013 (logos, badge artwork) are delegated by
`checks.evaluate`."""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

import numpy as np

from app.channels.checks._base import (
    Box,
    Env,
    Outcome,
    clamp_box,
    failed,
    find_terms,
    inside,
    missing,
    passed,
    product_box,
    rgb,
    text_lines,
)

# Lexicon names that belong to the target pack's own platform (a pack never flags itself).
PLATFORM_ALIASES: dict[str, tuple[str, ...]] = {
    "meta_catalog": ("instagram",),
    "facebook": ("instagram",),
}
_DIGIT_GAP = re.compile(r"(?<=\d)[\s.\-()]+(?=\d)")


@lru_cache(maxsize=64)
def _regex(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


def ch010(env: Env) -> Outcome:
    lines = text_lines(env.subject)
    if lines is None:
        return missing("ocr_unavailable")
    phone = _regex(str(env.params["phoneRegex"]))
    patterns = [str(p) for p in env.params.get("patterns") or []]
    for text, box in lines:
        if phone.search(_DIGIT_GAP.sub("", text)):
            return failed("no contact info", "phone number", box, kind="phone")
        for index, pattern in enumerate(patterns):
            if _regex(pattern).search(text):
                return failed("no contact info", "contact pattern", box, kind=_kind(index, pattern))
    return passed("no contact info", "none found")


def _kind(index: int, pattern: str) -> str:
    if "wa" in pattern:
        return "whatsapp"
    if "http" in pattern or "www" in pattern:
        return "url"
    if pattern.startswith("(?<!"):
        return "handle"
    return "email" if "@" in pattern else f"pattern_{index}"


def ch011(env: Env) -> Outcome:
    pixels = rgb(env.subject)
    if pixels is None:
        return missing("input_missing")
    found = detect_codes(pixels)
    if found:
        kind, region = found
        return failed("no QR code or barcode", kind, region, kind=kind)
    return passed("no QR code or barcode", "none found")


def detect_codes(pixels: np.ndarray) -> tuple[str, Box] | None:
    import cv2

    gray = cv2.cvtColor(pixels, cv2.COLOR_RGB2GRAY)
    h, w = gray.shape
    try:
        ok, points = cv2.QRCodeDetector().detect(gray)
    except cv2.error:
        ok, points = False, None
    if ok and points is not None:
        return "qr_code", _region(points, w, h)
    barcode = getattr(cv2, "barcode", None)
    if barcode is not None:
        try:
            ok, points = barcode.BarcodeDetector().detect(gray)
        except cv2.error:
            ok, points = False, None
        if ok and points is not None and len(points):
            return "barcode", _region(points, w, h)
    return None


def _region(points: np.ndarray, w: int, h: int) -> Box:
    pts = np.asarray(points, dtype=np.float64).reshape(-1, 2)
    x0, y0 = pts.min(axis=0)
    x1, y1 = pts.max(axis=0)
    return clamp_box([x0 / w, y0 / h, (x1 - x0) / w, (y1 - y0) / h])


def own_platform_names(platform: str, lexicon: list[str]) -> set[str]:
    key = platform.lower()
    own = {t for t in lexicon if t.lower().replace(" ", "") in key.replace("_", "")}
    own.update(PLATFORM_ALIASES.get(key, ()))
    return own


def ch012(env: Env) -> Outcome:
    lines = text_lines(env.subject)
    if lines is None:
        return missing("ocr_unavailable")
    lexicon = [str(t) for t in env.params.get("lexicon") or []]
    own = own_platform_names(env.pack.platform, lexicon)
    hit = find_terms(lines, [t for t in lexicon if t not in own])
    if hit:
        return failed("no other platform names", hit[0], hit[1], term=hit[0])
    return passed("no other platform names", "none found")


def _lexicon_check(env: Env, expected: str) -> Outcome:
    lines = text_lines(env.subject)
    if lines is None:
        return missing("ocr_unavailable")
    hit = find_terms(lines, [str(t) for t in env.params.get("lexicon") or []])
    if hit:
        return failed(expected, hit[0], hit[1], term=hit[0])
    return passed(expected, "none found")


def ch013(env: Env) -> Outcome:
    return _lexicon_check(env, "no fake platform badge wording")


def ch017(env: Env) -> Outcome:
    return _lexicon_check(env, "no promo wording")


def ch024(env: Env) -> Outcome:
    """Overlay text is written in Latin script (Bahasa Indonesia or English).

    Text printed on the product (inside the product box) and the halal mark artwork are not
    overlay copy and are skipped."""
    s = env.subject
    lines = text_lines(s)
    if lines is None:
        return missing("ocr_unavailable")
    skip: list[Box] = [b for b in (product_box(s),) if b]
    skip += [
        list(i["box"]) for i in s.layout or [] if i.get("role") == "halal_mark" and i.get("box")
    ]
    for text, box in lines:
        if box is not None and s.ocr is not None and any(inside(box, r) for r in skip):
            continue
        script = foreign_script(text)
        if script:
            return failed("Bahasa Indonesia or English", f"{script} script", box, script=script)
    return passed("Bahasa Indonesia or English", "latin script")


def foreign_script(text: str) -> str | None:
    for char in text:
        if not char.isalpha():
            continue
        name = unicodedata.name(char, "")
        if not name.startswith("LATIN"):
            return name.split(" ")[0].lower() or "unknown"
    return None


EVALUATORS = {
    "CH-010": ch010,
    "CH-011": ch011,
    "CH-012": ch012,
    "CH-013": ch013,
    "CH-017": ch017,
    "CH-024": ch024,
}
