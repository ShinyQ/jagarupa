"""Text vectors on the `embed` deployment (`text-embedding-3-large`, 3072 dims, research R7)."""

from __future__ import annotations

from typing import Any

from app.library.ai.limits import model_slot

MODEL = "text-embedding-3-large"
DIMENSIONS = 3072


class AoaiTextEmbedder:
    model = MODEL

    def __init__(self, client: Any, deployment: str) -> None:
        self._client = client
        self._deployment = deployment

    async def embed_text(self, text: str) -> list[float]:
        async with model_slot():
            response = await self._client.embeddings.create(
                model=self._deployment, input=text[:8000], dimensions=DIMENSIONS
            )
        vector = list(response.data[0].embedding)
        if len(vector) != DIMENSIONS:
            raise RuntimeError("embed deployment returned an unexpected vector size")
        return vector
