"""Kit input eligibility and suggestions (research R2, FR-003 to FR-006). No model call: products
come from the 003 library (composition-eligible, one cover per product cluster, then by quality)
and answers are pre-filled from library tags through `category_packs.yaml` `tagHints`."""

from __future__ import annotations

from collections import Counter
from typing import TYPE_CHECKING, Any

from app.library.models import LibraryAsset
from app.library.ports import AssetFilter

if TYPE_CHECKING:
    from app.brand.catalogs import BrandCatalogs
    from app.library.ports import LibraryDeps
    from app.tenancy.context import TenantContext

PRODUCT_CATEGORIES = ("product", "packaging")


def is_logo(asset: LibraryAsset) -> bool:
    return asset.composition_eligible and (asset.category == "logo" or asset.slot == "logo")


def is_product(asset: LibraryAsset) -> bool:
    return (
        asset.composition_eligible
        and asset.category in PRODUCT_CATEGORIES
        and asset.slot != "logo"
        and asset.files.working is not None
    )


def _score(asset: LibraryAsset) -> int:
    return asset.quality.score if asset.quality else 0


async def list_eligible(
    library: LibraryDeps, ctx: TenantContext, limit: int = 200
) -> tuple[list[LibraryAsset], list[LibraryAsset]]:
    """(logo candidates, product candidates) of the tenant, best quality first."""
    assets: list[LibraryAsset] = []
    cursor: str | None = None
    while len(assets) < limit:
        page, cursor = await library.repo.list_assets(ctx, AssetFilter(status="ready"), cursor, 100)
        assets.extend(asset for asset, _ in page)
        if not cursor:
            break
    logos = sorted((a for a in assets if is_logo(a)), key=_score, reverse=True)
    products = sorted((a for a in assets if is_product(a)), key=_score, reverse=True)
    return logos, products


def pick_products(products: list[LibraryAsset], max_products: int) -> list[LibraryAsset]:
    """One cover per product cluster by quality, then fill by quality (R2)."""
    picked: list[LibraryAsset] = []
    seen: set[str] = set()
    for asset in products:
        key = asset.skuClusterId or asset.id
        if key not in seen:
            seen.add(key)
            picked.append(asset)
    for asset in products:
        if len(picked) >= max_products:
            break
        if asset not in picked:
            picked.append(asset)
    return picked[:max_products]


def guess_category(assets: list[LibraryAsset], catalogs: BrandCatalogs) -> str | None:
    hints: dict[str, list[str]] = catalogs.category_packs.get("tagHints", {})
    votes: Counter[str] = Counter()
    for asset in assets:
        words: list[str] = []
        if asset.description:
            words += [t.lower() for t in asset.description.tags]
            words += asset.description.captionId.lower().split()
        if asset.productName:
            words += asset.productName.lower().split()
        for category, terms in hints.items():
            if any(term in words or any(term in w for w in words) for term in terms):
                votes[category] += 1
    if not votes:
        return None
    return votes.most_common(1)[0][0]


def prefill_answers(products: list[LibraryAsset], catalogs: BrandCatalogs) -> dict[str, Any]:
    answers: dict[str, Any] = {
        "channels": list(catalogs.channel_packs["defaultChannels"]),
        "halal": "unknown",
        "registration": "unknown",
    }
    category = guess_category(products, catalogs)
    if category:
        answers["category"] = category
    return answers
