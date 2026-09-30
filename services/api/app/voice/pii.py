"""Phone and email masking for transcripts (T028, FR-012). Masked before the draft is stored."""

from __future__ import annotations

import re

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# Indonesian mobile and landline numbers, digits possibly separated by spaces, dots or dashes.
PHONE = re.compile(r"(?<!\w)(?:\+?62|0)(?:[\s.-]?\d){8,13}(?!\w)")


def mask(text: str) -> tuple[str, list[dict[str, int | str]]]:
    """Replace emails and phone numbers with `*` of the same length (offsets stay valid)."""
    spans: list[tuple[int, int, str]] = []
    for pattern, kind in ((EMAIL, "email"), (PHONE, "phone")):
        for match in pattern.finditer(text):
            if any(s < match.end() and match.start() < e for s, e, _ in spans):
                continue
            spans.append((match.start(), match.end(), kind))
    spans.sort()
    chars = list(text)
    for start, end, _ in spans:
        for i in range(start, end):
            if not chars[i].isspace():
                chars[i] = "*"
    return "".join(chars), [{"start": s, "end": e, "kind": k} for s, e, k in spans[:20]]
