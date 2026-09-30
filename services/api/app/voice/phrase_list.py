"""Speech phrase list (T028, FR-009): the caller tenant's product names and variants, the brand
name, occasion labels, channel names and common marketplace terms, deduplicated and capped."""

from __future__ import annotations

from typing import Any

from app.voice.config import VoiceConfig

OCCASION_TERMS = (
    "Harbolnas",
    "12.12",
    "11.11",
    "9.9",
    "10.10",
    "gajian",
    "Ramadan",
    "Lebaran",
    "17 Agustus",
    "Natal",
    "Imlek",
    "Tahun Baru",
)
CHANNEL_TERMS = (
    "Shopee",
    "Tokopedia",
    "TikTok Shop",
    "Instagram",
    "WhatsApp",
    "GoFood",
    "GrabFood",
)


def build(
    config: VoiceConfig,
    products: list[dict[str, Any]],
    brand_name: str | None = None,
) -> list[str]:
    terms: list[str] = []
    if config.include_products:
        for product in products:
            terms.append(str(product.get("name") or ""))
            terms.extend(str(v) for v in product.get("variants") or [])
    if brand_name:
        terms.append(brand_name)
    if config.include_occasions:
        terms.extend(OCCASION_TERMS)
    if config.include_channels:
        terms.extend(CHANNEL_TERMS)
    terms.extend(config.marketplace_terms)
    seen: set[str] = set()
    out: list[str] = []
    for term in terms:
        clean = " ".join(term.split())[:50]
        key = clean.lower()
        if not clean or key in seen:
            continue
        seen.add(key)
        out.append(clean)
        if len(out) >= config.phrase_max:
            break
    return out
