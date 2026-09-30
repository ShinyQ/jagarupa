"""Check interface of the Guardian engine (T021).

Every code or text check is a pure function `run(cx: CheckContext, params: Params) -> CheckOutcome`
registered by check id. Checks never read files, call Azure or decide verdicts: the engine feeds
them decoded pixels, OCR words, embeddings and layout records, then maps outcomes to findings with
the Slop definition (severity, fix, target agent, gates) and the calibration file (params). A
check returns `status="fail"` only for a threshold it owns; missing inputs are `unavailable`
(reported, never a failure) and inapplicable inputs are `skipped`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np

Stage = Literal["in_loop", "final"]
Status = Literal["pass", "fail", "skipped", "unavailable"]
Box = tuple[float, float, float, float]
Params = dict[str, float]


@dataclass(frozen=True)
class OcrWord:
    """One Read 4.0 word: `box` is normalized `[x, y, w, h]` of the word polygon bounds."""

    text: str
    confidence: float
    box: Box


@dataclass(frozen=True)
class Fingerprint:
    """One entry of the brand's output ring (sameness history, data-model section 5)."""

    phash: str
    embedding: np.ndarray | None
    centroid: tuple[float, float]
    centered: bool


@dataclass
class LayoutBox:
    role: str
    box: Box
    text: str | None = None
    fontPx: float | None = None
    contrast: float | None = None


@dataclass
class CheckContext:
    """Everything a check may read. Images are RGB `uint8` arrays (H, W, 3); masks are `float32`
    in 0..1 at the evaluated image size."""

    stage: Stage
    image: np.ndarray
    engine_id: str = ""
    # Product (006 composite record in-loop, composed placement at final)
    product_box: Box | None = None
    product_mask: np.ndarray | None = None
    cutout: np.ndarray | None = None  # RGBA uint8 of the original 003 cutout
    composited: bool = True
    label_text: str | None = None
    product_embedding: np.ndarray | None = None
    cutout_embedding: np.ndarray | None = None
    # OCR words of the evaluated image (None: OCR unavailable)
    ocr: list[OcrWord] | None = None
    # Whole-image embedding and brand history for sameness
    image_embedding: np.ndarray | None = None
    history: list[Fingerprint] = field(default_factory=list)
    # Shot spec (in-loop) and brand rubric
    negative_space_zone: str | None = None
    palette_hex: list[str] = field(default_factory=list)
    forbidden: list[dict[str, Any]] = field(default_factory=list)
    reference_colorfulness: float | None = None
    # People presence (filled by the people check before the others that need it)
    faces: list[Box] = field(default_factory=list)
    hands: list[Box] = field(default_factory=list)
    # Final stage: composed-asset record and copy
    approved_copy: list[dict[str, str]] = field(default_factory=list)
    required_disclaimers: list[dict[str, str]] = field(default_factory=list)
    layout: list[LayoutBox] = field(default_factory=list)
    logo_box: Box | None = None
    brief_numbers: list[int] = field(default_factory=list)
    grade_recipe: dict[str, Any] | None = None
    ocr_params: dict[str, float] = field(default_factory=dict)
    # Text checks (final stage)
    copy_texts: list[str] = field(default_factory=list)
    brief_facts: list[str] = field(default_factory=list)
    register: str | None = None
    recent_captions: list[str] = field(default_factory=list)

    @property
    def people_present(self) -> bool:
        return bool(self.faces or self.hands)

    @property
    def size(self) -> tuple[int, int]:
        h, w = self.image.shape[:2]
        return w, h


@dataclass
class CheckOutcome:
    """Result of one check. `metrics` are raw numbers stored on the verdict; `params` are the
    message params (numbers and enums only). `fix`/`severity`/`target_agent` override the
    definition for this outcome only (for example SLP-C07 at the final stage routes to the
    Composer). `extra` carries additional findings as `(rule_id, severity, params)` tuples, for
    example a missing disclaimer that fails the rule id supplied with it."""

    check_id: str
    status: Status
    metrics: dict[str, float] = field(default_factory=dict)
    params: dict[str, str | int | float | bool] = field(default_factory=dict)
    region: Box | None = None
    evidence: str | None = None
    severity: str | None = None
    fix: str | None = None
    target_agent: str | None = None
    extra: list[dict[str, Any]] = field(default_factory=list)
    crops: dict[str, np.ndarray] = field(default_factory=dict)


CheckFn = Callable[[CheckContext, Params], CheckOutcome]


def outcome(check_id: str, status: Status, **kwargs: Any) -> CheckOutcome:
    return CheckOutcome(check_id=check_id, status=status, **kwargs)


def clamp_box(box: Box | list[float] | None) -> Box | None:
    """Normalized `[x, y, w, h]` clamped to the unit square; degenerate boxes become None."""
    if box is None or len(box) != 4:
        return None
    x, y, w, h = (float(v) for v in box)
    x = min(max(x, 0.0), 1.0)
    y = min(max(y, 0.0), 1.0)
    w = min(max(w, 0.0), 1.0 - x)
    h = min(max(h, 0.0), 1.0 - y)
    if w <= 0.0 or h <= 0.0:
        return None
    return (round(x, 4), round(y, 4), round(w, 4), round(h, 4))
