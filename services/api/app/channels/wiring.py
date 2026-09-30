"""Channels slice wiring (T047, T049): the catalog view, the channel pack provider (installed in the
006/008 `channel_checks` slot) and the `validate_channel_spec` service."""

from __future__ import annotations

from typing import Any

from app.campaign.hooks.channel_provider import set_channel_pack_provider
from app.channels.catalog import Catalog, catalog
from app.channels.provider import ChannelPackProviderImpl
from app.channels.validation import ChannelValidationService


class ChannelsService:
    def __init__(
        self,
        catalog: Catalog,
        provider: ChannelPackProviderImpl,
        validation: ChannelValidationService,
    ) -> None:
        self.catalog = catalog
        self.provider = provider
        self.validation = validation

    def catalog_view(self, lang: str | None = None) -> dict[str, Any]:
        """`ChannelCatalogView` (openapi.composer.yaml); labels are message keys, so `lang` does
        not change the payload."""
        del lang
        channels = []
        for pack in self.catalog.packs.values():
            item: dict[str, Any] = {
                "channelId": pack.channelId,
                "labelKey": pack.labelKey,
                "group": pack.group,
                "width": pack.width,
                "height": pack.height,
                "ratio": pack.ratio,
                "generationMode": pack.generationMode,
                "overlaysAllowed": pack.overlaysAllowed,
                "verified": pack.verified,
                "confidence": pack.confidence,
                "apiPublishable": pack.apiPublishable,
            }
            if pack.maxFileKb is not None:
                item["maxFileKb"] = pack.maxFileKb
            if pack.uploadGuideKey:
                item["uploadGuideKey"] = pack.uploadGuideKey
            channels.append(item)
        return {"catalogVersion": self.catalog.version, "channels": channels}

    async def close(self) -> None:
        if self.validation.ocr is not None:
            await self.validation.ocr.close()


def _ocr_client(settings: Any) -> Any:
    endpoint = getattr(settings, "azure_vision_endpoint", "") if settings is not None else ""
    if not endpoint:
        return None
    from app.channels.ocr import VisionReadClient

    return VisionReadClient(endpoint)


def build_channels(services: Any) -> ChannelsService:
    from app.composer.repository import ComposerRepository

    cat = catalog()
    storage = getattr(services, "composer_storage", None)
    campaign_repo = getattr(services, "campaign_repo", None)
    library_blobs = getattr(services, "library_blobs", None)
    provider = ChannelPackProviderImpl(
        cat,
        storage=storage,
        library_repo=getattr(services, "library_repo", None),
        library_blobs=library_blobs,
    )
    validation = ChannelValidationService(
        cat,
        provider,
        repository=ComposerRepository(campaign_repo) if campaign_repo is not None else None,
        storage=storage,
        library_blobs=library_blobs,
        ocr=_ocr_client(getattr(services, "settings", None)),
    )
    set_channel_pack_provider(provider)
    # 011 MCP tool `validate_channel_spec` calls the same service through its port.
    from app.campaign_library import channel_check

    channel_check.register(validation)
    return ChannelsService(cat, provider, validation)
