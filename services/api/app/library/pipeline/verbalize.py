"""Verbalize (T031, research R6): one structured call per asset on `chat` (fallback handled by
the adapter), mapped onto the record. User-edited fields are never overwritten (FR-023), the
logo slot stays `logo` (FR-014), people are only counted (FR-043), and phone numbers and emails
are redacted in code before storage and indexing."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from app.library.models import Description, Models
from app.library.pipeline.normalize import encode_jpeg, resized
from app.library.pipeline.state import AssetFailed, AssetWork

if TYPE_CHECKING:
    from app.library.config import LibraryConfig
    from app.library.ports import LibraryDeps

_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
# Indonesian mobile (08xx, +62 8xx, 62 8xx) and landlines ((021) 555-1234): any run of digits
# with separators holding 9 or more digits, optionally starting with + or (.
_PHONE = re.compile(r"(?:\+|\()?\d(?:[\s\-.()]{0,2}\d){8,}")
_WA = re.compile(r"\b(?:wa|whatsapp|telp|tel|hp|phone)\s*[:.]?\s*$", re.IGNORECASE)
_EFFORTS = ("low", "medium", "high", "xhigh")


def redact(text: str | None) -> str | None:
    """Remove emails and phone numbers; collapse the leftover whitespace."""
    if text is None:
        return None
    out = _EMAIL.sub(" ", text)
    out = _PHONE.sub(" ", out)
    out = re.sub(r"[ \t]{2,}", " ", out)
    out = re.sub(r"\s+([,.;:])", r"\1", out).strip(" \t-:;,")
    out = _WA.sub("", out).strip(" \t-:;,")
    return out


def redact_list(values: list[str]) -> list[str]:
    out: list[str] = []
    for value in values:
        cleaned = redact(value) or ""
        if cleaned and cleaned not in out:
            out.append(cleaned)
    return out


def model_input(image, long_edge: int) -> bytes:
    return encode_jpeg(resized(image, long_edge), 85)


def apply_verbalization(config: LibraryConfig, work: AssetWork, data: dict[str, Any]) -> None:
    """Map validated verbalization v1 output onto the asset (pure; tested without models)."""
    asset = work.asset
    edited = set(asset.userEdited)
    if "category" not in edited:
        asset.category = "logo" if asset.slot == "logo" else data["category"]
    asset.categoryConfidence = float(data["categoryConfidence"])
    is_product = config.is_product(asset.category)
    if "productName" not in edited:
        asset.productName = (redact(data.get("productNameGuess")) or None) if is_product else None
    if "variant" not in edited:
        asset.variant = (redact(data.get("variant")) or None) if is_product else None

    tags = redact_list(list(data.get("tags") or []))
    if "tags" in edited and asset.description is not None:
        tags = list(asset.description.tags)
    ocr = redact(data.get("ocrText")) or None
    asset.description = Description(
        captionId=(redact(data.get("captionId")) or "")[:600],
        captionEn=(redact(data.get("captionEn")) or "")[:600],
        scene=(redact(data.get("scene")) or None),
        props=redact_list(list(data.get("props") or []))[:12],
        tags=tags[:20],
        hasText=bool(data.get("hasText")),
        ocrText=ocr[:1000] if ocr else None,
    )

    count = int(data.get("peopleCount") or 0)
    asset.people.count = count
    if asset.people.consent not in ("granted", "declined"):
        needs = count > 0 or asset.category in config.consentCategories
        asset.people.consent = "unknown" if needs else "not_applicable"

    work.framing_model = int(data["framingScore"]) if data.get("framingScore") is not None else None
    work.framing_issues = list(data.get("framingIssues") or [])
    work.model_tips = list(data.get("retakeTipIds") or [])


async def verbalize(deps: LibraryDeps, work: AssetWork, user: str) -> None:
    assert work.image is not None
    payload = model_input(work.image, deps.config.images.modelLongEdge)
    try:
        result = await deps.ai.verbalizer.describe(payload, slot=work.asset.slot, user=user)
    except Exception as exc:
        raise AssetFailed("verbalizer_unavailable", "verbalize") from exc
    work.usage.add(result.usage)
    apply_verbalization(deps.config, work, result.data)
    models = work.asset.models or Models()
    models.verbalizerDeployment = result.deployment
    models.verbalizerModel = result.model
    models.verbalizerEffort = result.effort if result.effort in _EFFORTS else None  # type: ignore[assignment]
    work.asset.models = models
