"""Input of the channel check evaluators (CH-001 to CH-027).

One `CheckSubject` per composed asset or validated image. Every field except the file facts is
optional: an evaluator that needs a missing input returns `not_evaluated` with a reason
(`ocr_unavailable`, `lineage_unavailable`, `input_missing`), never a guess. Boxes are normalized
`[x, y, w, h]` fractions of the canvas.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from PIL import Image


@dataclass
class OcrLine:
    text: str
    box: list[float]


@dataclass
class CheckSubject:
    width: int
    height: int
    bytes: int
    format: str  # declared extension: jpg | png | webp | ...
    data: bytes | None = None  # encoded file (metadata read-back, format sniffing)
    image: Image.Image | None = None  # decoded RGB pixels
    layout: list[dict[str, Any]] | None = None  # composed-asset layout boxes (role, box, text)
    overlay_log: list[str] | None = None  # roles the Composer drew on top of the photo
    ocr: list[OcrLine] | None = None
    product_box: list[float] | None = None
    product_mask: Image.Image | None = None  # "L" mask at canvas size, 255 = product
    cutout_reference: Image.Image | None = None  # RGBA real cutout at the product box size
    lineage: dict[str, Any] | None = None  # composed-asset lineage (operations, rawGenerationIds)
    generation_mode: str | None = None
    metadata: dict[str, Any] | None = None  # {digitalSourceType, xmpWritten, forbiddenFound}
    source_upscale: float | None = None  # max upscale applied to the source pixels
    quality_used: int | None = None
    ai_label_present: bool | None = None
    listing_hashes: list[str] = field(default_factory=list)  # perceptual hashes of sibling files
    listing_count: int | None = None  # images in the channel listing export (activates CH-025)
    variant_hex: str | None = None
    safe_zone: dict[str, int] | None = None  # effective zone used by the Composer (px)
