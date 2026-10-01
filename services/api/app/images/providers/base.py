"""Provider protocol, request and event types, error mapping (FR-028, research R1, R2).

Adapters are private to the images slice; only `ImageService` obtains them from the registry,
which always wraps them in `SafeProvider`.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal, Protocol

from app.images import sizing
from app.images.capabilities import ImageCapabilities, SafetyDecision, Size, SizePlan

if TYPE_CHECKING:
    from app.images.pricing import Usage

TokenProvider = Callable[[], Awaitable[str]]
ErrorKind = Literal["throttled", "unavailable", "timeout", "content_filter", "bad_request"]


@dataclass
class ProviderRequest:
    """One call to an engine. `size` is always explicit (FR-031); `prompt` already carries the
    no-text suffix; references are ordered by caller priority and trimmed to the capability."""

    prompt: str
    size: Size
    quality: str | None
    references: list[bytes] = field(default_factory=list)
    mask: bytes | None = None
    seed: int | None = None
    partial_images: int = 0


@dataclass
class ImageEvent:
    kind: Literal["partial", "final"]
    data: bytes
    index: int = 0
    usage: Usage | None = None
    safety: SafetyDecision | None = None


class ProviderError(Exception):
    def __init__(
        self,
        kind: ErrorKind,
        *,
        status: int | None = None,
        retry_after: float | None = None,
        stage: Literal["prompt", "output"] = "output",
        category: str | None = None,
    ) -> None:
        super().__init__(f"{kind} (status {status})")
        self.kind = kind
        self.status = status
        self.retry_after = retry_after
        self.stage = stage
        self.category = category


def retry_after_seconds(headers: Mapping[str, str] | None) -> float | None:
    if not headers:
        return None
    lowered = {k.lower(): v for k, v in headers.items()}
    for key, scale in (
        ("retry-after-ms", 0.001),
        ("x-ms-retry-after-ms", 0.001),
        ("retry-after", 1),
    ):
        value = lowered.get(key)
        if value:
            try:
                return max(0.0, float(value) * scale)
            except ValueError:
                continue
    return None


_FILTER_MARKERS = ("content_filter", "content_policy_violation", "responsibleaipolicyviolation")


def map_http_error(status: int, headers: Mapping[str, str] | None, body: Any) -> ProviderError:
    """Shared mapping: 429 throttled, 5xx and 404 unavailable, filter codes content_filter."""
    text = body if isinstance(body, str) else json.dumps(body or {}, default=str)
    lowered = text.lower()
    if status == 429:
        return ProviderError("throttled", status=status, retry_after=retry_after_seconds(headers))
    if any(marker in lowered for marker in _FILTER_MARKERS):
        stage = "prompt" if "prompt" in lowered or "input" in lowered else "output"
        return ProviderError("content_filter", status=status, stage=stage)
    if status in (404, 408) or status >= 500:
        return ProviderError("unavailable", status=status)
    return ProviderError("bad_request", status=status)


class ImageProvider(Protocol):
    engine_id: str

    def capabilities(self) -> ImageCapabilities: ...

    def plan_size(self, target: Size, gen_request: Size | None = None) -> SizePlan: ...

    def generate(self, req: ProviderRequest) -> AsyncIterator[ImageEvent]: ...

    def edit(self, req: ProviderRequest) -> AsyncIterator[ImageEvent]: ...


class BaseAdapter:
    """Shared behavior: capabilities from the catalog and size planning."""

    def __init__(
        self,
        caps: ImageCapabilities,
        *,
        endpoint: str,
        model: str,
        request_style: dict[str, Any],
        token: TokenProvider,
        timeout: float,
        api_key: str | None = None,
    ) -> None:
        self.engine_id = caps.engine_id
        self._caps = caps
        self.endpoint = endpoint
        self.model = model
        self.style = request_style
        self.token = token
        self.timeout = timeout
        # JR_AUTH_MODE=keys only: the account key replaces the bearer token.
        self.api_key = api_key

    def capabilities(self) -> ImageCapabilities:
        return self._caps

    def plan_size(self, target: Size, gen_request: Size | None = None) -> SizePlan:
        return sizing.plan(self._caps, target, gen_request)

    def _require_endpoint(self) -> str:
        if not self.endpoint:
            raise ProviderError("unavailable", status=None)
        return self.endpoint.rstrip("/")
