"""Azure Vision clients for the Guardian (T018, research R4 and R5).

Image Analysis 4.0 Read (`features=read`) and multimodal image embeddings 4.0 on
`AZURE_VISION_ENDPOINT` (East US), keyless with the managed identity (`Cognitive Services User`).
Images are downscaled to at most 1536 px JPEG before upload; each call gets one retry with backoff
and a timeout. Pixels are transient in East US; nothing is stored there.
"""

from __future__ import annotations

import asyncio
import io
import logging
from typing import TYPE_CHECKING, Any

import httpx
from PIL import Image

from app.core.azure_auth import auth_headers
from app.guardian.checks.base import OcrWord, clamp_box

if TYPE_CHECKING:
    from azure.core.credentials_async import AsyncTokenCredential

logger = logging.getLogger(__name__)

SCOPE = "https://cognitiveservices.azure.com/.default"
READ_API_VERSION = "2024-02-01"
MAX_EDGE = 1536
RETRIES = 1
BACKOFF_S = 0.8


def downscale_jpeg(data: bytes, max_edge: int = MAX_EDGE, quality: int = 88) -> bytes:
    """JPEG copy with the long edge at most `max_edge` (RGB, no metadata)."""
    with Image.open(io.BytesIO(data)) as img:
        img = img.convert("RGB")
        scale = max_edge / max(img.size)
        if scale < 1:
            img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
        out = io.BytesIO()
        img.save(out, "JPEG", quality=quality)
        return out.getvalue()


def parse_read(payload: dict[str, Any], width: int, height: int) -> list[OcrWord]:
    """Words with polygon bounds normalized to the uploaded image size."""
    words: list[OcrWord] = []
    blocks = ((payload.get("readResult") or {}).get("blocks")) or []
    for block in blocks:
        for line in block.get("lines") or []:
            for word in line.get("words") or []:
                poly = word.get("boundingPolygon") or []
                xs = [float(p.get("x", 0)) for p in poly]
                ys = [float(p.get("y", 0)) for p in poly]
                if not xs or not ys or width <= 0 or height <= 0:
                    continue
                box = clamp_box(
                    (
                        min(xs) / width,
                        min(ys) / height,
                        (max(xs) - min(xs)) / width,
                        (max(ys) - min(ys)) / height,
                    )
                )
                if box is None:
                    continue
                words.append(
                    OcrWord(
                        text=str(word.get("text") or ""),
                        confidence=float(word.get("confidence") or 0.0),
                        box=box,
                    )
                )
    return words


async def with_retry(call: Any, what: str) -> Any:
    last: Exception | None = None
    for attempt in range(RETRIES + 1):
        try:
            return await call()
        except (httpx.HTTPError, TimeoutError, RuntimeError) as exc:
            last = exc
            status = getattr(getattr(exc, "response", None), "status_code", None)
            if status is not None and 400 <= status < 500 and status != 429:
                break
            logger.warning("%s failed (attempt %d): %s", what, attempt + 1, type(exc).__name__)
            if attempt < RETRIES:
                await asyncio.sleep(BACKOFF_S * (attempt + 1))
    assert last is not None
    raise last


class VisionReadClient:
    """`POST {endpoint}/computervision/imageanalysis:analyze?features=read`."""

    def __init__(
        self,
        endpoint: str,
        credential: AsyncTokenCredential,
        *,
        client: httpx.AsyncClient | None = None,
        timeout: float = 20.0,
    ) -> None:
        if not endpoint:
            raise RuntimeError("AZURE_VISION_ENDPOINT is not configured")
        self._url = (
            f"{endpoint.rstrip('/')}/computervision/imageanalysis:analyze"
            f"?api-version={READ_API_VERSION}&features=read"
        )
        self._credential = credential
        self._client = client or httpx.AsyncClient(timeout=timeout)

    async def read(self, image: bytes) -> list[OcrWord]:
        jpeg = downscale_jpeg(image)
        with Image.open(io.BytesIO(jpeg)) as img:
            width, height = img.size

        async def call() -> list[OcrWord]:
            auth = await auth_headers(self._credential, SCOPE)
            response = await self._client.post(
                self._url,
                content=jpeg,
                headers={
                    **auth,
                    "Content-Type": "application/octet-stream",
                },
            )
            response.raise_for_status()
            return parse_read(response.json(), width, height)

        return await with_retry(call, "vision read")

    async def close(self) -> None:
        await self._client.aclose()
