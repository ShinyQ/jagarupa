"""Provider registry (FR-029 to FR-031, research R1): one adapter per engine built from the
catalog and app settings, ALWAYS wrapped in `SafeProvider`. Request preparation lives here too:
references trimmed in caller priority, role `logo` refused, masks refused on engines without
mask support unless optional, explicit size, and the no-text suffix on every prompt."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from app.images.capabilities import REFERENCE_PRIORITY, ImageCapabilities, ImageOp, SizePlan
from app.images.catalog import EngineConfig, ImageCatalog
from app.images.providers.aoai import AoaiImagesProvider
from app.images.providers.base import BaseAdapter, ProviderRequest, TokenProvider
from app.images.providers.bfl import BflProvider
from app.images.providers.mai import MaiProvider
from app.images.providers.safe import SafeProvider
from app.images.safety import ImageSafety

COGNITIVE_SCOPE = "https://cognitiveservices.azure.com/.default"

AdapterFactory = Callable[..., BaseAdapter]
ADAPTERS: dict[str, AdapterFactory] = {
    "aoai": AoaiImagesProvider,
    "bfl": BflProvider,
    "mai": MaiProvider,
}


class ReferenceRefused(ValueError):
    """A caller passed a reference the layer never sends (role `logo`) or a required mask to an
    engine without mask support. Programming errors of the caller, not seller input."""


@dataclass
class PreparedRequest:
    request: ProviderRequest
    roles: list[str]
    dropped: int
    masked: bool


def prepare_request(
    op: ImageOp,
    caps: ImageCapabilities,
    plan: SizePlan,
    quality: str | None,
    no_text_suffix: str,
    partial_images: int,
    extra_suffix: str = "",
) -> PreparedRequest:
    if any(ref.role == "logo" for ref in op.references):
        raise ReferenceRefused("logo references are never sent to an image engine (VI)")
    refs = sorted(
        op.references,
        key=lambda r: REFERENCE_PRIORITY.index(r.role) if r.role in REFERENCE_PRIORITY else 99,
    )
    limit = caps.max_reference_images if op.operation == "edit" else 0
    kept = refs[:limit]
    mask = op.mask
    if mask is not None and not caps.mask:
        if not op.mask_optional:
            raise ReferenceRefused(f"{caps.engine_id} has no mask support")
        mask = None
    prompt = op.prompt.strip()
    if extra_suffix:
        prompt = f"{prompt} {extra_suffix.strip()}"
    prompt = f"{prompt} {no_text_suffix.strip()}"
    return PreparedRequest(
        request=ProviderRequest(
            prompt=prompt,
            size=plan.request,
            quality=quality,
            references=[r.data for r in kept],
            mask=mask,
            seed=op.seed,
            partial_images=partial_images if caps.streaming_partials else 0,
        ),
        roles=[r.role for r in kept],
        dropped=len(refs) - len(kept),
        masked=mask is not None,
    )


def default_token_provider() -> TokenProvider:
    from azure.identity.aio import get_bearer_token_provider

    from app.core.azure_auth import default_credential

    return get_bearer_token_provider(default_credential(), COGNITIVE_SCOPE)


class ProviderRegistry:
    def __init__(
        self,
        catalog: ImageCatalog,
        safety: ImageSafety,
        *,
        timeout: float = 120.0,
        token: TokenProvider | None = None,
        adapters: dict[str, AdapterFactory] | None = None,
        adapter_kwargs: dict[str, dict[str, Any]] | None = None,
        api_key_for: Callable[[str], str | None] | None = None,
    ) -> None:
        self.catalog = catalog
        self.safety = safety
        self.timeout = timeout
        self._token = token
        self._adapters = {**ADAPTERS, **(adapters or {})}
        self._adapter_kwargs = adapter_kwargs or {}
        self._api_key_for = api_key_for
        self._built: dict[str, SafeProvider] = {}

    async def _lazy_token(self) -> str:
        if self._token is None:
            self._token = default_token_provider()
        return await self._token()

    def build(self, engine_id: str) -> SafeProvider:
        cfg: EngineConfig = self.catalog.config(engine_id)
        caps = self.catalog.capabilities(engine_id)
        factory = self._adapters[cfg.endpoint_kind]
        endpoint = self.catalog.endpoints.get(engine_id, "")
        extra: dict[str, Any] = {}
        if self._api_key_for is not None:
            key = self._api_key_for(endpoint)
            if key:
                extra["api_key"] = key
        adapter = factory(
            caps,
            endpoint=endpoint,
            model=self.catalog.deployment(engine_id),
            request_style=cfg.request_style,
            token=self._lazy_token,
            timeout=self.timeout,
            **self._adapter_kwargs.get(cfg.endpoint_kind, {}),
            **extra,
        )
        return SafeProvider(adapter, self.safety)

    def get(self, engine_id: str) -> SafeProvider:
        provider = self._built.get(engine_id)
        if provider is None:
            provider = self._built[engine_id] = self.build(engine_id)
        return provider

    def all(self) -> list[SafeProvider]:
        return [self.get(engine_id) for engine_id in self.catalog.engines]

    async def close(self) -> None:
        for provider in self._built.values():
            await provider.close()
