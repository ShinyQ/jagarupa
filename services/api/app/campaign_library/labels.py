"""Sanitized short labels for campaign library outputs (FR-017, FR-018, FR-026).

Labels are built from data (product name, occasion and goal ids), never from model text. Free
text read from records is untrusted: control, invisible and bidirectional characters and markup
are removed, whitespace collapsed and the result truncated to the declared limit.
"""

from __future__ import annotations

import re
import unicodedata

_MARKUP = re.compile(r"<[^>]{0,200}>|!?\[([^\]]{0,200})\]\([^)]{0,500}\)|[`*_#>|]{2,}")
_WS = re.compile(r"\s+")
_INVISIBLE = {
    "\u200b",
    "\u200c",
    "\u200d",
    "\u2060",
    "\ufeff",
    "\u00ad",
}
_BIDI = {chr(c) for c in (*range(0x202A, 0x202F), *range(0x2066, 0x206A), 0x200E, 0x200F, 0x061C)}


def sanitize_text(value: object, limit: int) -> str:
    if not isinstance(value, str) or not value:
        return ""
    text = _MARKUP.sub(lambda m: m.group(1) or " ", value)
    out = []
    for ch in text:
        if ch in _INVISIBLE or ch in _BIDI:
            continue
        category = unicodedata.category(ch)
        if category in ("Cc", "Cf", "Co", "Cs"):
            out.append(" " if ch in "\t\n\r" else "")
            continue
        out.append(ch)
    return _WS.sub(" ", "".join(out)).strip()[:limit].strip()


def humanize_id(value: str | None) -> str:
    return (value or "").replace("_", " ").strip()


def campaign_label(product_name: str | None, occasion: str | None, goal: str | None) -> str:
    """`<product> - <occasion or goal>` from data only (at most 120 characters)."""
    product = sanitize_text(product_name or "", 80)
    tail = humanize_id(occasion if occasion and occasion != "none" else goal)
    label = " - ".join(p for p in (product, tail) if p)
    return sanitize_text(label, 120)


def aspect_ratio(width: object, height: object) -> str:
    try:
        w, h = int(width), int(height)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return ""
    if w <= 0 or h <= 0:
        return ""
    from math import gcd

    d = gcd(w, h)
    ratio = f"{w // d}:{h // d}"
    return ratio if len(ratio) <= 9 else f"{round(w / h, 2)}:1"[:9]
