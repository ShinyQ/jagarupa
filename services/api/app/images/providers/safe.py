"""`SafeProvider` (FR-043, FR-044, research R1): wraps every adapter at registry construction.
For engines whose built-in filter is `no` or `unverified` it screens the prompt before the call
and analyzes every emitted image (partial and final) before yielding it, so no adapter and no
caller can bypass Content Safety. Discarded bytes are never yielded."""

from __future__ import annotations

from collections.abc import AsyncIterator, Callable
from typing import Any

from app.images.capabilities import ImageCapabilities, SafetyDecision, Size, SizePlan
from app.images.providers.base import ImageEvent, ImageProvider, ProviderRequest
from app.images.safety import ImageSafety, SafetyDiscarded


class SafeProvider:
    def __init__(self, inner: ImageProvider, safety: ImageSafety) -> None:
        self._inner = inner
        self._safety = safety
        self.engine_id = inner.engine_id

    @property
    def inner(self) -> ImageProvider:
        return self._inner

    @property
    def safety_required(self) -> bool:
        return self._inner.capabilities().safety_required

    def capabilities(self) -> ImageCapabilities:
        return self._inner.capabilities()

    def plan_size(self, target: Size, gen_request: Size | None = None) -> SizePlan:
        return self._inner.plan_size(target, gen_request)

    async def _guard(
        self, req: ProviderRequest, call: Callable[[ProviderRequest], AsyncIterator[ImageEvent]]
    ) -> AsyncIterator[ImageEvent]:
        required = self.safety_required
        if required:
            await self._safety.screen_prompt(req.prompt)
        async for event in call(req):
            if required:
                decision = await self._safety.analyze(event.data)
                if decision.action == "discarded":
                    event.data = b""
                    raise SafetyDiscarded(decision)
            else:
                decision = SafetyDecision(
                    required=False, action="not_required", source="builtin_filter"
                )
            event.safety = decision
            yield event

    def generate(self, req: ProviderRequest) -> AsyncIterator[ImageEvent]:
        return self._guard(req, self._inner.generate)

    def edit(self, req: ProviderRequest) -> AsyncIterator[ImageEvent]:
        return self._guard(req, self._inner.edit)

    async def close(self) -> Any:
        closer = getattr(self._inner, "close", None)
        if closer is not None:
            return await closer()
        return None
