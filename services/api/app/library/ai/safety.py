"""Azure AI Content Safety image screen (research R5, constitution V/XI). Keyless (Entra)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.library.ai.limits import model_slot
from app.library.ports import SafetyResult

if TYPE_CHECKING:
    from azure.core.credentials_async import AsyncTokenCredential

SAFETY_CATEGORIES = ("Hate", "SelfHarm", "Sexual", "Violence")
API_VERSION = "2023-10-01"


class ContentSafetyScreen:
    """`ContentSafetyClient.analyze_image`; returns the max severity (0, 2, 4, 6) and the
    categories at or above 2. Raises on any failure; the pipeline retries then fails closed."""

    api_version = API_VERSION

    def __init__(self, endpoint: str, credential: AsyncTokenCredential) -> None:
        if not endpoint:
            raise RuntimeError("AZURE_CONTENT_SAFETY_ENDPOINT is not configured")
        from azure.ai.contentsafety.aio import ContentSafetyClient

        self._client: Any = ContentSafetyClient(endpoint, credential, api_version=API_VERSION)

    async def analyze(self, image: bytes) -> SafetyResult:
        from azure.ai.contentsafety.models import AnalyzeImageOptions, ImageData

        async with model_slot():
            response = await self._client.analyze_image(
                AnalyzeImageOptions(image=ImageData(content=image))
            )
        max_severity = 0
        flagged: list[str] = []
        for item in response.categories_analysis or []:
            category = str(item.category)
            severity = int(item.severity or 0)
            max_severity = max(max_severity, severity)
            if severity >= 2 and category in SAFETY_CATEGORIES and category not in flagged:
                flagged.append(category)
        return SafetyResult(max_severity=max_severity, categories=flagged)

    async def close(self) -> None:
        await self._client.close()
