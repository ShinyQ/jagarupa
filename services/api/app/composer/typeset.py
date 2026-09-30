"""Typesetting (T022, FR-017, FR-018, FR-021, FR-022, research R7).

Vendored 004 OFL fonts only (`assets/fonts/fonts.yaml`), Pillow BASIC layout, greedy line breaking
on spaces (no hyphenation, no truncation, no re-casing). Font size searches down from the template
size to the role minimum. Emoji never reach the image. Glyphs missing from the brand font fall back
to the legal font; glyphs missing from both are dropped and reported (`CMP-TXT-03`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml
from PIL import ImageFont

from app.core.config import SERVICE_ROOT

FONT_DIR = SERVICE_ROOT / "assets" / "fonts"
LEGAL_FALLBACK = ("Inter", 400)
_EMOJI = re.compile(
    "[\U0001f000-\U0001faff\U00002600-\U000027bf\U0001f1e6-\U0001f1ff\u200d\ufe0f\u20e3]"
)
_NOTDEF = "\U0010fffd"


@lru_cache
def _families() -> dict[str, dict[int, Path]]:
    data = yaml.safe_load((FONT_DIR / "fonts.yaml").read_text(encoding="utf-8"))
    out: dict[str, dict[int, Path]] = {}
    for fam in data["families"]:
        out[fam["family"]] = {int(w): FONT_DIR / f["path"] for w, f in fam["files"].items()}
    return out


def font_path(family: str, weight: int) -> tuple[Path, str, int]:
    """Nearest vendored weight of `family`; unknown families use the legal fallback."""
    fams = _families()
    if family not in fams:
        family, weight = LEGAL_FALLBACK
    files = fams[family]
    best = min(files, key=lambda w: (abs(w - weight), -w))
    return files[best], family, best


@lru_cache(maxsize=256)
def load_font(family: str, weight: int, px: int) -> ImageFont.FreeTypeFont:
    path, _, _ = font_path(family, weight)
    return ImageFont.truetype(str(path), px, layout_engine=ImageFont.Layout.BASIC)


@lru_cache(maxsize=4096)
def _has_glyph(family: str, weight: int, char: str) -> bool:
    if char.isspace():
        return True
    font = load_font(family, weight, 32)
    mask = font.getmask(char)
    missing = font.getmask(_NOTDEF)
    return not (mask.size == missing.size and bytes(mask) == bytes(missing))


def strip_emoji(text: str) -> str:
    return re.sub(r"\s{2,}", " ", _EMOJI.sub("", text)).strip()


def coverage(text: str, family: str, weight: int) -> str:
    """Characters of `text` the font cannot render."""
    return "".join(dict.fromkeys(c for c in text if not _has_glyph(family, weight, c)))


def format_idr(value: int, lang: str) -> str:
    if lang == "en":
        return f"IDR {value:,}"
    return "Rp" + f"{value:,}".replace(",", ".")


def format_percent_off(percent: int, lang: str) -> str:
    return f"{percent}% off" if lang == "en" else f"Diskon {percent}%"


def text_width(font: ImageFont.FreeTypeFont, text: str) -> int:
    return int(round(font.getlength(text)))


def line_height(font: ImageFont.FreeTypeFont) -> int:
    ascent, descent = font.getmetrics()
    px = font.size
    return int(round(max(px * 1.1, min(ascent + descent, px * 1.25))))


def wrap(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    """Greedy line breaking on spaces and explicit line breaks; a single word wider than the box
    stays whole on its own line (never hyphenated or cut)."""
    lines: list[str] = []
    for paragraph in text.split("\n"):
        current = ""
        for word in paragraph.split():
            trial = f"{current} {word}".strip()
            if not current or text_width(font, trial) <= max_width:
                current = trial
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
    return lines or [""]


@dataclass
class Fitted:
    text: str
    family: str
    weight: int
    px: int
    lines: list[str]
    width: int
    height: int
    fits: bool
    dropped_glyphs: str = ""


def fit(
    text: str,
    *,
    family: str,
    weight: int,
    box_w: int,
    box_h: int,
    start_px: int,
    min_px: int,
    max_lines: int,
    fallback: tuple[str, int] = LEGAL_FALLBACK,
) -> Fitted:
    """Largest size from `start_px` down to `min_px` whose wrapped lines fit `max_lines` and the
    box. When nothing fits, the text is laid out whole at `min_px` and `fits` is False."""
    clean = strip_emoji(text)
    dropped = ""
    missing = coverage(clean, family, weight)
    if missing:
        fb_missing = coverage(clean, *fallback)
        if len(fb_missing) < len(missing):
            path_family, path_weight = fallback
            family, weight = path_family, path_weight
            missing = fb_missing
        if missing:
            dropped = missing
            clean = "".join(c for c in clean if c not in missing)
    _, family, weight = font_path(family, weight)
    start_px = max(start_px, min_px)
    px = start_px
    while True:
        font = load_font(family, weight, px)
        lines = wrap(clean, font, box_w)
        width = max(text_width(font, line) for line in lines)
        height = line_height(font) * len(lines)
        ok = len(lines) <= max_lines and width <= box_w and height <= box_h
        if ok or px <= min_px:
            return Fitted(clean, family, weight, px, lines, width, height, ok, dropped)
        px = max(min_px, px - max(1, px // 24))
