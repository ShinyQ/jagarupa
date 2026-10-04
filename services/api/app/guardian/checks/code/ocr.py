"""OCR stray text (feature 007, research R4): SLP-C07.

In-loop (base image): readable words outside the product region are stray; words inside the
product region are the label and feed product fidelity (`label_words`). Final (composed asset):
OCR lines are aligned to the approved copy and the required disclaimers with rapidfuzz; unmatched
lines outside the product are stray (routed to the Composer) and each required disclaimer must be
present, else an extra finding fails the disclaimer's own rule id.
"""

from __future__ import annotations

import re

from rapidfuzz import fuzz

from app.guardian.checks.base import (
    Box,
    CheckContext,
    CheckFn,
    CheckOutcome,
    OcrWord,
    Params,
    outcome,
)
from app.guardian.checks.code._img import box_center, point_in_box, union_box

_PUNCT_SPACING = re.compile(r"\s*([.,:;!?%/()\-+*])\s*")
_SPACES = re.compile(r"\s+")
_LABEL_SEPARATORS = re.compile(r"[;,/|\u2022]")


def normalize_text(text: str) -> str:
    """Lowercase, collapse whitespace and drop spacing around punctuation."""
    value = _PUNCT_SPACING.sub(r"\1", text.lower())
    return _SPACES.sub(" ", value).strip()


def label_tokens(text: str) -> str:
    """Label text as tokens: lowercase, with `;`, `,`, `/` and newlines as spaces."""
    return _SPACES.sub(" ", _LABEL_SEPARATORS.sub(" ", text.lower())).strip()


def _readable(cx: CheckContext, min_length: int | None = None) -> list[OcrWord]:
    min_conf = float(cx.ocr_params.get("minConfidence", 0.5))
    min_len = int(cx.ocr_params.get("minLength", 2)) if min_length is None else min_length
    return [
        w for w in (cx.ocr or []) if w.confidence >= min_conf and len(w.text.strip()) >= min_len
    ]


def _in_product(cx: CheckContext, box: Box) -> bool:
    return point_in_box(box_center(box), cx.product_box)


def label_words(cx: CheckContext, min_length: int | None = None) -> list[OcrWord]:
    """Readable words whose box center lies inside the product box (the product label).

    `min_length` overrides the stray-text minimum; fidelity passes 1 so short label tokens such
    as the "5" in "Level 5" still count."""
    if cx.product_box is None:
        return []
    return [w for w in _readable(cx, min_length) if _in_product(cx, w.box)]


def group_lines(words: list[OcrWord]) -> list[list[OcrWord]]:
    """Group words into lines by vertical overlap, each line sorted left to right."""
    lines: list[list[OcrWord]] = []
    for word in sorted(words, key=lambda w: (w.box[1] + w.box[3] / 2, w.box[0])):
        top, bottom = word.box[1], word.box[1] + word.box[3]
        placed = False
        for line in lines:
            ltop = min(w.box[1] for w in line)
            lbot = max(w.box[1] + w.box[3] for w in line)
            overlap = min(bottom, lbot) - max(top, ltop)
            if overlap > 0.5 * min(word.box[3], lbot - ltop):
                line.append(word)
                placed = True
                break
        if not placed:
            lines.append([word])
    return [sorted(line, key=lambda w: w.box[0]) for line in lines]


def _in_loop(cx: CheckContext, params: Params) -> CheckOutcome:
    stray = [w for w in _readable(cx) if not _in_product(cx, w.box)]
    count = len(stray)
    failed = count > int(params.get("maxWords", 0))
    return outcome(
        "SLP-C07",
        "fail" if failed else "pass",
        metrics={"strayWords": float(count)},
        params={"words": count},
        region=union_box([w.box for w in stray]) if failed else None,
    )


def _disclaimer_region(cx: CheckContext) -> Box | None:
    boxes = [b.box for b in cx.layout if b.role in ("disclaimer", "footer")]
    return union_box(boxes)


def _final(cx: CheckContext, params: Params) -> CheckOutcome:
    stray_ratio = float(cx.ocr_params.get("strayRatio", 0.85))
    disc_ratio = float(cx.ocr_params.get("disclaimerRatio", 0.97))
    min_len = int(cx.ocr_params.get("minLength", 2))
    words = _readable(cx)
    lines = group_lines(words)
    approved = [normalize_text(item.get("text", "")) for item in cx.approved_copy]
    approved += [normalize_text(item.get("text", "")) for item in cx.required_disclaimers]
    approved = [t for t in approved if t]

    stray_lines: list[list[OcrWord]] = []
    worst = 1.0
    for line in lines:
        text = normalize_text(" ".join(w.text for w in line))
        if len(text) < min_len:
            continue
        line_box = union_box([w.box for w in line])
        if line_box is not None and _in_product(cx, line_box):
            continue
        best = max((fuzz.partial_ratio(text, a) / 100.0 for a in approved), default=0.0)
        worst = min(worst, best)
        if best < stray_ratio:
            stray_lines.append(line)

    # Normalize per line: joining first glues a line-final "." onto the next line's first word.
    line_texts = [normalize_text(" ".join(w.text for w in line)) for line in lines]
    ocr_text = " ".join(line_texts)
    ocr_tokens = {tok for text in line_texts for tok in text.split()}
    extra: list[dict] = []
    missing = 0
    for disclaimer in cx.required_disclaimers:
        expected = normalize_text(disclaimer.get("text", ""))
        if not expected:
            continue
        ratio = fuzz.partial_ratio(expected, ocr_text) / 100.0 if ocr_text else 0.0
        all_words = all(tok in ocr_tokens for tok in expected.split())
        if ratio < disc_ratio or not all_words:
            missing += 1
            extra.append(
                {
                    "ruleId": disclaimer.get("ruleId") or "GRD-LAY-01",
                    "severity": "BLOCKER",
                    "fix": "post",
                    "targetAgent": "composer",
                    "region": _disclaimer_region(cx),
                    "params": {},
                }
            )

    count = sum(len(line) for line in stray_lines)
    failed = count > int(params.get("maxWords", 0))
    return outcome(
        "SLP-C07",
        "fail" if failed else "pass",
        metrics={
            "strayWords": float(count),
            "strayLines": float(len(stray_lines)),
            "minLineRatio": round(worst, 4),
            "missingDisclaimers": float(missing),
        },
        params={"words": count},
        region=union_box([w.box for line in stray_lines for w in line]) if failed else None,
        fix="post" if failed else None,
        target_agent="composer" if failed else None,
        extra=extra,
    )


def stray_text(cx: CheckContext, params: Params) -> CheckOutcome:
    if cx.ocr is None:
        return outcome("SLP-C07", "unavailable")
    if cx.stage == "final":
        return _final(cx, params)
    return _in_loop(cx, params)


CHECKS: dict[str, CheckFn] = {"SLP-C07": stray_text}
