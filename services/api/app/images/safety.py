"""Image safety path (FR-043 to FR-049, research R9, constitution V).

Prompt screen (text moderation plus the `jr-id-terms` and `jr-brand-banned` blocklists) before
calls to engines without a verified built-in filter; image analysis of every output (partials
included) on a JPEG copy at most 4 MB and 2048 px. Worst severity 0 passes, 2 `needs_review`,
4 or above discards (bytes never stored). Any Content Safety error is retried once, then fails
closed.
"""

from __future__ import annotations

import asyncio
import io
import logging
from typing import Protocol

from app.guardrails.image_safety import SAFETY_CATEGORIES, SafetyResult, TextSafetyResult
from app.images.capabilities import SafetyDecision
from app.images.providers.base import ProviderError

logger = logging.getLogger(__name__)

REVIEW_MIN = 2
DISCARD_MIN = 4
MAX_ANALYSIS_BYTES = 4 * 1024 * 1024
MAX_ANALYSIS_EDGE = 2048
ANALYSIS_TIMEOUT_SECONDS = 10.0


class ContentSafetyPort(Protocol):
    async def analyze(self, image: bytes) -> SafetyResult: ...

    async def analyze_text(self, text: str, blocklists: list[str]) -> TextSafetyResult: ...


class SafetyUnavailable(Exception):
    """Content Safety failed twice for a required analysis (`IMAGE_SAFETY_UNAVAILABLE`)."""


class SafetyDiscarded(Exception):
    """An output reached severity 4 or above; its bytes were dropped in memory."""

    def __init__(self, decision: SafetyDecision) -> None:
        super().__init__("image discarded by Content Safety")
        self.decision = decision


def decide(result: SafetyResult) -> SafetyDecision:
    severities = {c: int(result.severities.get(c, 0)) for c in SAFETY_CATEGORIES}
    worst = max([result.max_severity, *severities.values()])
    if worst >= DISCARD_MIN:
        action = "discarded"
    elif worst >= REVIEW_MIN:
        action = "needs_review"
    else:
        action = "pass"
    worst = worst if worst in (0, 2, 4, 6) else min((0, 2, 4, 6), key=lambda v: abs(v - worst))
    return SafetyDecision(
        required=True,
        action=action,  # type: ignore[arg-type]
        worst=worst,
        categories=severities,
        source="content_safety",
    )


def analysis_copy(data: bytes) -> bytes:
    """JPEG copy within the Content Safety limits (4 MB, long edge at most 2048 px)."""
    from PIL import Image

    image = Image.open(io.BytesIO(data))
    image.load()
    image = image.convert("RGB")
    image.thumbnail((MAX_ANALYSIS_EDGE, MAX_ANALYSIS_EDGE))
    for quality in (85, 70, 55, 40):
        out = io.BytesIO()
        image.save(out, format="JPEG", quality=quality)
        if out.tell() <= MAX_ANALYSIS_BYTES:
            return out.getvalue()
    raise SafetyUnavailable("analysis copy too large")


class ImageSafety:
    def __init__(
        self,
        client: ContentSafetyPort | None,
        blocklists: list[str],
        timeout: float = ANALYSIS_TIMEOUT_SECONDS,
    ) -> None:
        self.client = client
        self.blocklists = blocklists
        self.timeout = timeout
        self.calls = 0

    async def _twice(self, call):
        if self.client is None:
            raise SafetyUnavailable("AZURE_CONTENT_SAFETY_ENDPOINT is not configured")
        for attempt in range(2):
            try:
                self.calls += 1
                return await asyncio.wait_for(call(), timeout=self.timeout)
            except Exception as exc:  # noqa: BLE001 - any failure retries once, then fails closed
                if attempt == 1:
                    raise SafetyUnavailable(type(exc).__name__) from exc
                logger.warning("content safety retry: %s", type(exc).__name__)
        raise AssertionError("unreachable")

    async def screen_prompt(self, prompt: str) -> None:
        """Raise a prompt-stage `content_filter` error on severity 4+ or a blocklist hit."""
        client = self.client
        result: TextSafetyResult = await self._twice(
            lambda: client.analyze_text(prompt, self.blocklists)  # type: ignore[union-attr]
        )
        if result.blocklist_hit or result.max_severity >= DISCARD_MIN:
            category = result.categories[0] if result.categories else "Blocklist"
            raise ProviderError("content_filter", stage="prompt", category=category)

    async def analyze(self, image: bytes) -> SafetyDecision:
        payload = analysis_copy(image)
        client = self.client
        result: SafetyResult = await self._twice(
            lambda: client.analyze(payload)  # type: ignore[union-attr]
        )
        return decide(result)
