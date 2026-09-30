"""Shared builders for image engine tests (fixtures only, no runtime mode)."""

from __future__ import annotations

from app.images.catalog import ImageCatalog
from app.images.pricing import PriceTable, Pricing
from app.images.quality import ImagePolicy
from tests.conftest import make_settings


def catalog(**overrides) -> ImageCatalog:
    return ImageCatalog.load(make_settings(**overrides))


def policy() -> ImagePolicy:
    return ImagePolicy.load(make_settings().platform_config_path)


def pricing(**overrides) -> Pricing:
    settings = make_settings(**overrides)
    return Pricing(
        PriceTable.load(settings.image_pricing_path), policy(), ImageCatalog.load(settings)
    )
