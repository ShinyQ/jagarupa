"""Azure Vision multimodal embeddings 4.0 image vectors (research R7). Keyless (Entra)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import httpx

from app.core.azure_auth import auth_headers
from app.library.ai.limits import model_slot

if TYPE_CHECKING:
    from azure.core.credentials_async import AsyncTokenCredential

SCOPE = "https://cognitiveservices.azure.com/.default"
API_VERSION = "2024-02-01"
MODEL_VERSION = "2023-04-15"
DIMENSIONS = 1024


class VisionImageEmbedder:
    """`POST {endpoint}/computervision/retrieval:vectorizeImage` with the image bytes."""

    model_version = MODEL_VERSION

    def __init__(
        self,
        endpoint: str,
        credential: AsyncTokenCredential,
        *,
        client: httpx.AsyncClient | None = None,
        timeout: float = 30.0,
    ) -> None:
        if not endpoint:
            raise RuntimeError("AZURE_VISION_ENDPOINT is not configured")
        self._url = (
            f"{endpoint.rstrip('/')}/computervision/retrieval:vectorizeImage"
            f"?api-version={API_VERSION}&model-version={MODEL_VERSION}"
        )
        self._credential = credential
        self._client = client or httpx.AsyncClient(timeout=timeout)

    async def embed_image(self, image: bytes) -> list[float]:
        auth = await auth_headers(self._credential, SCOPE)
        async with model_slot():
            response = await self._client.post(
                self._url,
                content=image,
                headers={
                    **auth,
                    "Content-Type": "application/octet-stream",
                },
            )
        response.raise_for_status()
        vector = response.json().get("vector")
        if not isinstance(vector, list) or len(vector) != DIMENSIONS:
            raise RuntimeError("vectorizeImage returned an unexpected vector")
        return [float(v) for v in vector]

    async def close(self) -> None:
        await self._client.aclose()
