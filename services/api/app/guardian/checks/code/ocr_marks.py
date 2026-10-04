"""Final-gate OCR preparation for composed assets (feature 007 SLP-C07, feature 009 handoff).

Two known false positives of the exact-text checks on Composer output:

- Glyph confusions: in sans-serif fonts the capital I and the lowercase l (and 1, |) are drawn
  alike, so OCR reads the AI label "Dibuat dengan AI" as "Dibuat dengan Al" and the required
  disclaimer looks missing. Words of an OCR line that spell a required disclaimer under that
  folding are snapped to the disclaimer's own tokens; no other word changes.
- Placed marks: the brand logo and the halal mark are artwork the Composer placed from the brand
  kit and the platform; their glyphs (a wordmark such as "Bu Sari") are not stray copy. Words whose
  center lies inside the logo or halal mark box are left out of the code checks.
"""

from __future__ import annotations

from dataclasses import replace

from app.guardian.checks.base import Box, OcrWord
from app.guardian.checks.code._img import box_center, point_in_box
from app.guardian.checks.code.ocr import group_lines, normalize_text

_FOLD = str.maketrans({"l": "i", "1": "i", "|": "i", "!": "i", "0": "o"})


def fold(text: str) -> str:
    """Normalized text with the I/l/1/| and O/0 confusions collapsed."""
    return normalize_text(text).translate(_FOLD)


def reconcile_disclaimers(words: list[OcrWord], disclaimers: list[str]) -> list[OcrWord]:
    """`words` with each run that spells a required disclaimer (folded) carrying its exact text."""
    snapped: dict[int, str] = {}
    lines = group_lines(words)
    for text in disclaimers:
        tokens = text.split()
        want = [fold(t) for t in tokens]
        if not want:
            continue
        for line in lines:
            got = [fold(w.text) for w in line]
            for i in range(len(line) - len(want) + 1):
                if got[i : i + len(want)] != want:
                    continue
                for word, token in zip(line[i : i + len(want)], tokens, strict=True):
                    if normalize_text(word.text) != normalize_text(token):
                        snapped[id(word)] = token
    if not snapped:
        return words
    return [replace(w, text=snapped[id(w)]) if id(w) in snapped else w for w in words]


def outside_marks(words: list[OcrWord], boxes: list[Box]) -> list[OcrWord]:
    """`words` without those centered inside a placed logo or halal mark box."""
    if not boxes:
        return words
    return [w for w in words if not any(point_in_box(box_center(w.box), b) for b in boxes)]
