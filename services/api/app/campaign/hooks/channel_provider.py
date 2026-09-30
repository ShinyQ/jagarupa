"""Slot for the 009 channel pack provider (research R15).

The 009 channels wiring installs its provider at startup; the 006 default rules hook and the 008
rules hook both call `get_channel_pack_provider()` for `channel_checks` and pack group resolution,
so neither imports feature 009 code.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext


class ChannelPackProvider(Protocol):
    def resolve_group(self, ref: str) -> dict[str, Any]:
        """`channel/<name>[@version]` to `{groupId, version, resolved}`."""

    async def channel_checks(
        self,
        ctx: TenantContext,
        composed: dict[str, Any],
        brand: Any,
        ocr: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        """`channel-check.v1` result dicts for one composed asset."""


_provider: ChannelPackProvider | None = None


def set_channel_pack_provider(provider: ChannelPackProvider | None) -> None:
    global _provider
    _provider = provider


def get_channel_pack_provider() -> ChannelPackProvider | None:
    return _provider
