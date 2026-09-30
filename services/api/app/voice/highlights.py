"""Highlight rules for mapped voice brief fields (T036, FR-031, FR-032, research R8)."""

from __future__ import annotations

from typing import Any

REQUIRED_FIELDS = frozenset({"product", "goal", "channels", "languages"})


def overlaps(span: tuple[int, int] | None, low_spans: list[tuple[int, int]]) -> bool:
    if span is None:
        return False
    start, end = span
    return any(s < end and start < e for s, e in low_spans)


def decide(
    field: str,
    status: str,
    confidence: float,
    *,
    threshold: float,
    quote_span: tuple[int, int] | None = None,
    low_spans: list[tuple[int, int]] | None = None,
    ambiguous: bool = False,
) -> tuple[bool, str]:
    """(highlight, highlightReason) for one field state."""
    if ambiguous:
        return True, "ambiguous"
    if status == "missing":
        return (True, "missing_required") if field in REQUIRED_FIELDS else (False, "none")
    if status in ("from_settings", "not_supported"):
        return False, "none"
    if status == "inferred":
        return True, "inferred"
    if confidence < threshold:
        return True, "low_confidence"
    if overlaps(quote_span, low_spans or []):
        return True, "low_speech_confidence"
    return False, "none"


def apply_suggestions(
    states: list[dict[str, Any]], proposed: dict[str, str], touched: dict[str, str]
) -> None:
    """FR-032: a field the seller already typed keeps her value; a differing voice value becomes
    a suggestion ("Ganti jadi ...?") and never blocks the start."""
    for state in states:
        name = state["field"]
        if name not in touched or state["status"] in ("missing", "from_settings", "not_supported"):
            continue
        voice_value = proposed.get(name, "")
        if voice_value and voice_value.strip().lower() != touched[name].strip().lower():
            state["suggestion"] = True
            state["highlight"] = False
            state["highlightReason"] = "none"


def open_count(states: list[dict[str, Any]], confirmed: set[str]) -> int:
    return sum(1 for s in states if s.get("highlight") and s["field"] not in confirmed)
