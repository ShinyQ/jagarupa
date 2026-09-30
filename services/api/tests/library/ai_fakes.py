"""Deterministic AI doubles for library tests (test fixtures only, never a runtime mode).

They implement the `app.library.ports` AI protocols without network calls:
- safety: severity from `FakeSafety.severity` (default 0), or raise when `fail` is set;
- verbalizer: a valid verbalization v1 payload; `responder(image, slot)` can override fields;
- embedders: vectors derived from pixels / tokens so identical inputs give identical vectors;
- segmenter: a centered rectangle mask covering about 40% of the frame.
"""

from __future__ import annotations

import hashlib
import io
import math
from collections.abc import Callable
from typing import Any

from PIL import Image, ImageDraw

from app.library.models import IngestUsage
from app.library.ports import AiClients, SafetyResult, Verbalization


class FakeSafety:
    api_version = "2024-09-01"

    def __init__(self, severity: int = 0, fail: bool = False) -> None:
        self.severity = severity
        self.fail = fail
        self.calls = 0

    async def analyze(self, image: bytes) -> SafetyResult:
        self.calls += 1
        if self.fail:
            raise RuntimeError("content safety unavailable")
        return SafetyResult(
            max_severity=self.severity, categories=["Violence"] if self.severity else []
        )


def default_verbalization(slot: str) -> dict[str, Any]:
    logo = slot == "logo"
    return {
        "category": "logo" if logo else "product",
        "categoryConfidence": 0.9,
        "productNameGuess": None if logo else "Sambal Bawang",
        "variant": None if logo else "Level 5",
        "scene": "meja kayu",
        "props": [],
        "peopleCount": 0,
        "hasText": True,
        "ocrText": "SAMBAL BAWANG hubungi 0812-3456-7890",
        "captionId": "Botol sambal di atas meja kayu.",
        "captionEn": "A jar of chili sauce on a wooden table.",
        "tags": ["sambal", "botol"],
        "framingScore": 80,
        "framingIssues": [],
        "retakeTipIds": [],
    }


class FakeVerbalizer:
    def __init__(
        self,
        responder: Callable[[bytes, str], dict[str, Any]] | None = None,
        fail: bool = False,
    ) -> None:
        self.responder = responder
        self.fail = fail
        self.calls = 0
        self.users: list[str] = []

    async def describe(self, image_jpeg: bytes, *, slot: str, user: str) -> Verbalization:
        self.calls += 1
        self.users.append(user)
        if self.fail:
            raise RuntimeError("chat and chat-fallback unavailable")
        data = default_verbalization(slot)
        if self.responder is not None:
            data.update(self.responder(image_jpeg, slot))
        return Verbalization(
            data=data,
            deployment="chat",
            model="gpt-6-luna",
            effort="xhigh",
            usage=IngestUsage(verbalizerCalls=1, inputTokens=100, outputTokens=50),
        )


def _normalize(values: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in values)) or 1.0
    return [v / norm for v in values]


class FakeImageEmbedder:
    model_version = "2023-04-15"

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.calls = 0

    async def embed_image(self, image: bytes) -> list[float]:
        self.calls += 1
        if self.fail:
            raise RuntimeError("vision unavailable")
        with Image.open(io.BytesIO(image)) as img:
            small = img.convert("RGB").resize((8, 8))
            pixels = [c / 255.0 - 0.5 for px in small.getdata() for c in px]  # 192 values
        return _normalize([pixels[i % len(pixels)] + 0.001 * (i % 7) for i in range(1024)])


class FakeTextEmbedder:
    model = "text-embedding-3-large"

    def __init__(self) -> None:
        self.calls = 0

    async def embed_text(self, text: str) -> list[float]:
        self.calls += 1
        vec = [0.0] * 3072
        for token in text.lower().split():
            idx = int(hashlib.sha256(token.encode()).hexdigest()[:8], 16) % 3072
            vec[idx] += 1.0
        vec[0] += 0.01
        return _normalize(vec)


class FakeSegmenter:
    name = "rembg:fake"

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail
        self.calls = 0

    async def mask(self, image: Image.Image) -> Image.Image:
        self.calls += 1
        if self.fail:
            raise RuntimeError("segmenter error")
        w, h = image.size
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rectangle(
            [int(w * 0.2), int(h * 0.2), int(w * 0.8), int(h * 0.85)], fill=255
        )
        return mask


def fake_ai(**kwargs: Any) -> AiClients:
    return AiClients(
        safety=kwargs.get("safety") or FakeSafety(),
        verbalizer=kwargs.get("verbalizer") or FakeVerbalizer(),
        image_embedder=kwargs.get("image_embedder") or FakeImageEmbedder(),
        text_embedder=kwargs.get("text_embedder") or FakeTextEmbedder(),
        segmenter=kwargs.get("segmenter") or FakeSegmenter(),
    )


def make_jpeg(
    color: tuple[int, int, int] = (200, 40, 30), size=(1200, 1600), seed: int = 0
) -> bytes:
    """A synthetic product-like photo: plain background with a colored block."""
    img = Image.new("RGB", size, (235, 230, 220))
    draw = ImageDraw.Draw(img)
    w, h = size
    offset = (seed * 37) % max(1, w // 10)
    draw.rectangle([w * 0.3 + offset, h * 0.25, w * 0.7 + offset, h * 0.8], fill=color)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=90)
    return buf.getvalue()
