"""Shared Azure AI Content Safety client (constitution V and XI). Keyless (Entra).

Moved from the 003 library adapters (feature 005, research R9) so the library ingest screen and
the image engine layer use one client. Image analysis returns the worst severity (0, 2, 4, 6) and
per-category severities; text analysis adds the configured blocklists. Every method raises on
failure: callers retry, then fail closed.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager, nullcontext
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from azure.core.credentials_async import AsyncTokenCredential

SAFETY_CATEGORIES = ("Hate", "SelfHarm", "Sexual", "Violence")
API_VERSION = "2023-10-01"

Slot = Callable[[], AbstractAsyncContextManager[Any]]


@dataclass
class SafetyResult:
    max_severity: int
    categories: list[str]
    severities: dict[str, int] = field(default_factory=dict)


@dataclass
class TextSafetyResult:
    max_severity: int
    categories: list[str]
    blocklist_hit: bool = False


def _no_slot() -> AbstractAsyncContextManager[Any]:
    return nullcontext()


class ContentSafetyScreen:
    """`ContentSafetyClient.analyze_image` / `analyze_text`. `slot` bounds concurrent calls
    (the library passes its model-call semaphore)."""

    api_version = API_VERSION

    def __init__(
        self, endpoint: str, credential: AsyncTokenCredential, slot: Slot | None = None
    ) -> None:
        if not endpoint:
            raise RuntimeError("AZURE_CONTENT_SAFETY_ENDPOINT is not configured")
        from azure.ai.contentsafety.aio import ContentSafetyClient

        self._client: Any = ContentSafetyClient(endpoint, credential, api_version=API_VERSION)
        self._slot = slot or _no_slot

    async def analyze(self, image: bytes) -> SafetyResult:
        from azure.ai.contentsafety.models import AnalyzeImageOptions, ImageData

        async with self._slot():
            response = await self._client.analyze_image(
                AnalyzeImageOptions(image=ImageData(content=image))
            )
        return _result(response.categories_analysis or [])

    async def analyze_text(self, text: str, blocklists: list[str]) -> TextSafetyResult:
        from azure.ai.contentsafety.models import AnalyzeTextOptions

        options = AnalyzeTextOptions(
            text=text[:10000],
            blocklist_names=blocklists or None,
            halt_on_blocklist_hit=bool(blocklists),
        )
        async with self._slot():
            response = await self._client.analyze_text(options)
        base = _result(response.categories_analysis or [])
        hit = bool(getattr(response, "blocklists_match", None))
        return TextSafetyResult(base.max_severity, base.categories, hit)

    async def close(self) -> None:
        await self._client.close()


def _result(items: list[Any]) -> SafetyResult:
    max_severity = 0
    flagged: list[str] = []
    severities = dict.fromkeys(SAFETY_CATEGORIES, 0)
    for item in items:
        category = str(item.category)
        severity = int(item.severity or 0)
        max_severity = max(max_severity, severity)
        if category in SAFETY_CATEGORIES:
            severities[category] = max(severities[category], severity)
            if severity >= 2 and category not in flagged:
                flagged.append(category)
    return SafetyResult(max_severity=max_severity, categories=flagged, severities=severities)
