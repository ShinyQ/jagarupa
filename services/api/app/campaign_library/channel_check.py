"""Channel check port (feature 011, FR-019): `validate_channel_spec` exposes the 009 service
unchanged. 009 registers its implementation at api startup with `register(impl)`; until then the
internal route answers 503 `CHANNEL_CHECK_UNAVAILABLE` (tool error `INTERNAL` on MCP)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext


class ChannelCheck(Protocol):
    async def validate(self, ctx: TenantContext, request: dict[str, Any]) -> dict[str, Any]:
        """009 `validate-channel-spec.request.v1` in, response v1 out. Image references resolve
        only inside the context tenant's storage; raise `JrError("NOT_FOUND")` for a missing or
        foreign image or composed asset and `JrError("VALIDATION_ERROR")` for an unknown
        channel."""


_impl: ChannelCheck | None = None


def register(impl: ChannelCheck | None) -> None:
    global _impl
    _impl = impl


def get() -> ChannelCheck | None:
    return _impl
