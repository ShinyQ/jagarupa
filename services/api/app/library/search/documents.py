"""Search documents of `kind: library` in `assets-idx` (contracts/library/assets-idx.*.json).

Only primary, non-deleted, non-quarantined assets are indexed. No pixels, storage paths, links,
uploader or personal data: the document is built from an explicit field list.
"""

from __future__ import annotations

from typing import Any

from app.library.models import LibraryAsset

# Bahasa labels used only to enrich the text embedding (UI labels live in messages/*.json).
_CATEGORY_TEXT = {
    "product": "produk product",
    "packaging": "kemasan packaging",
    "logo": "logo",
    "store_front": "tampak depan toko store front",
    "store_interior": "interior toko store interior",
    "staff": "karyawan staff",
    "owner": "pemilik owner",
    "prop": "properti prop",
    "background": "latar background",
    "lifestyle": "gaya hidup lifestyle",
    "menu": "menu",
    "other": "lainnya other",
}


def indexable(asset: LibraryAsset) -> bool:
    return (
        asset.status in ("ready", "needs_review")
        and asset.duplicate.isPrimary
        and asset.safety.status in ("pass", "needs_review")
        and asset.purgeState == "none"
    )


def embedding_text(asset: LibraryAsset) -> str:
    """Text for the `embed` vector: name, variant, captions, tags and category label (R7)."""
    desc = asset.description
    parts = [
        asset.productName or "",
        asset.variant or "",
        desc.captionId if desc else "",
        desc.captionEn if desc else "",
        " ".join(desc.tags) if desc else "",
        _CATEGORY_TEXT.get(asset.category, asset.category),
    ]
    return " | ".join(part for part in parts if part)


def build_document(
    asset: LibraryAsset,
    *,
    text_vector: list[float] | None = None,
    image_vector: list[float] | None = None,
) -> dict[str, Any]:
    """Merge-or-upload document; vectors are only included when given (merge keeps the rest)."""
    desc = asset.description
    quality = asset.quality
    doc: dict[str, Any] = {
        "id": asset.id,
        "tenantId": asset.tenantId,
        "kind": "library",
        "status": asset.status,
        "isPrimary": asset.duplicate.isPrimary,
        "category": asset.category,
        "skuClusterId": asset.skuClusterId,
        "productName": asset.productName,
        "variant": asset.variant,
        "captionId": desc.captionId if desc else None,
        "captionEn": desc.captionEn if desc else None,
        "ocrText": desc.ocrText if desc else None,
        "tags": list(desc.tags) if desc else [],
        "dominantColors": [c.hex for c in asset.dominantColors],
        "qualityScore": quality.score if quality else None,
        "qualityBand": quality.band if quality else None,
        "peopleCount": asset.people.count,
        "consentStatus": asset.people.consent,
        "safetyStatus": asset.safety.status,
        "cutoutStatus": asset.cutout.status,
        "createdAt": asset.createdAt,
    }
    if text_vector is not None:
        doc["textVector"] = text_vector
    if image_vector is not None:
        doc["imageVector"] = image_vector
    return doc


INDEX_FIELDS = frozenset(
    {
        "id",
        "tenantId",
        "kind",
        "status",
        "isPrimary",
        "category",
        "skuClusterId",
        "productName",
        "variant",
        "captionId",
        "captionEn",
        "ocrText",
        "tags",
        "dominantColors",
        "qualityScore",
        "qualityBand",
        "peopleCount",
        "consentStatus",
        "safetyStatus",
        "cutoutStatus",
        "createdAt",
        "textVector",
        "imageVector",
    }
)
