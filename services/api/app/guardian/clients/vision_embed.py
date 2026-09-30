"""Image embeddings for fidelity and sameness (T018, research R5 and R6).

Wraps the 003 `VisionImageEmbedder` (multimodal embeddings 4.0, 1024 d) with the Guardian's
downscale, timeout and single retry. A failure is reported as missing (`GRD-EMB-01`), never as a
fidelity or sameness failure.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

import numpy as np

from app.guardian.clients.vision_read import downscale_jpeg, with_retry

if TYPE_CHECKING:
    from azure.core.credentials_async import AsyncTokenCredential

TIMEOUT_S = 15.0


class VisionEmbedClient:
    def __init__(self, embedder: Any) -> None:
        self._embedder = embedder

    @classmethod
    def create(cls, endpoint: str, credential: AsyncTokenCredential) -> VisionEmbedClient:
        from app.library.ai.vision import VisionImageEmbedder

        return cls(VisionImageEmbedder(endpoint, credential, timeout=TIMEOUT_S))

    async def embed(self, image: bytes) -> np.ndarray:
        jpeg = downscale_jpeg(image, max_edge=1024)

        async def call() -> np.ndarray:
            vector = await asyncio.wait_for(self._embedder.embed_image(jpeg), TIMEOUT_S)
            return np.asarray(vector, dtype=np.float32)

        return await with_retry(call, "vision embed")

    async def close(self) -> None:
        closer = getattr(self._embedder, "close", None)
        if closer is not None:
            await closer()
