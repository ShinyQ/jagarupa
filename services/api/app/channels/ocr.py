"""Azure AI Vision Read OCR for `validate_channel_spec` (research R15, R16).

Image Analysis 4.0 `features=read`, keyless (Entra token for Cognitive Services). The 007 final gate
passes its own Read lines to the provider, so this client only runs for the validation service.
Lines come back as `OcrLine` with normalized `[x, y, w, h]` boxes.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

import httpx

from app.channels.provider import ocr_lines
from app.core.azure_auth import auth_headers, close_credential

if TYPE_CHECKING:
    from azure.core.credentials_async import AsyncTokenCredential

    from app.channels.checks.subject import OcrLine

logger = logging.getLogger(__name__)

SCOPE = "https://cognitiveservices.azure.com/.default"
API_VERSION = "2024-02-01"


class VisionReadClient:
    def __init__(
        self,
        endpoint: str,
        credential: AsyncTokenCredential | None = None,
        *,
        client: httpx.AsyncClient | None = None,
        timeout: float = 20.0,
    ) -> None:
        if not endpoint:
            raise RuntimeError("AZURE_VISION_ENDPOINT is not configured")
        self._url = (
            f"{endpoint.rstrip('/')}/computervision/imageanalysis:analyze"
            f"?api-version={API_VERSION}&features=read"
        )
        self._credential = credential
        self._owns_credential = credential is None
        self._client = client or httpx.AsyncClient(timeout=timeout)

    def _cred(self) -> AsyncTokenCredential:
        if self._credential is None:
            from app.core.azure_auth import cognitive_credential

            self._credential = cognitive_credential(None, "vision")
        return self._credential

    async def read(self, image: bytes, width: int, height: int) -> list[OcrLine]:
        auth = await auth_headers(self._cred(), SCOPE)
        response = await self._client.post(
            self._url,
            content=image,
            headers={
                **auth,
                "Content-Type": "application/octet-stream",
            },
        )
        response.raise_for_status()
        return parse_read(response.json(), width, height)

    async def close(self) -> None:
        await self._client.aclose()
        if self._owns_credential and self._credential is not None:
            await close_credential(self._credential)


def parse_read(body: dict[str, Any], width: int, height: int) -> list[OcrLine]:
    raw = [
        line
        for block in ((body.get("readResult") or {}).get("blocks") or [])
        for line in block.get("lines") or []
    ]
    return ocr_lines(raw, width, height) or []
