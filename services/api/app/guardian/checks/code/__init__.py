"""Deterministic image code checks of the Guardian (feature 007, research R3 to R7)."""

from __future__ import annotations

from app.guardian.checks.base import CheckFn
from app.guardian.checks.code import (
    color_grade,
    composition,
    fidelity,
    grounding,
    layout,
    ocr,
    palette,
    sameness,
    skin,
)
from app.guardian.checks.code.ocr import label_words
from app.guardian.checks.code.people import detect_people, people_crops
from app.guardian.checks.code.sameness import fingerprint

CODE_CHECKS: dict[str, CheckFn] = {
    **palette.CHECKS,
    **color_grade.CHECKS,
    **skin.CHECKS,
    **ocr.CHECKS,
    **sameness.CHECKS,
    **fidelity.CHECKS,
    **composition.CHECKS,
    **grounding.CHECKS,
    **layout.CHECKS,
}

__all__ = ["CODE_CHECKS", "detect_people", "fingerprint", "label_words", "people_crops"]
