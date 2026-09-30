"""Composer test doubles (tests only; there is no runtime mock mode)."""

from __future__ import annotations

import io

from PIL import Image, ImageDraw

from app.composer.storage import link_expiry, location
from app.core.errors import JrError


class MemComposerStorage:
    def __init__(self, platform: dict[str, bytes] | None = None) -> None:
        self.blobs: dict[tuple[str, str], bytes] = {}
        self.platform = dict(platform or {})
        self.writes = 0

    async def put(self, ctx, ref: str, data: bytes, *, ai: bool) -> None:
        loc = location(ctx, ref)
        self.blobs[(loc.container, loc.blob_name)] = bytes(data)
        self.writes += 1

    async def read(self, ctx, ref: str) -> bytes:
        loc = location(ctx, ref)
        if (loc.container, loc.blob_name) not in self.blobs:
            raise JrError("NOT_FOUND")
        return self.blobs[(loc.container, loc.blob_name)]

    async def read_link(self, ctx, ref: str, file_name: str) -> tuple[str, str]:
        loc = location(ctx, ref)
        if (loc.container, loc.blob_name) not in self.blobs:
            raise JrError("NOT_FOUND")
        return f"https://blob.test/{loc.container}/{loc.blob_name}?sig=test", link_expiry()

    async def read_platform(self, relative: str) -> bytes | None:
        return self.platform.get(relative)


def halal_png() -> bytes:
    img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse((8, 8, 248, 248), fill=(20, 110, 60, 255))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()
