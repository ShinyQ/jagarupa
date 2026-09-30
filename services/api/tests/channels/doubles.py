"""In-process doubles and fixtures for the channel checks (no Azure)."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any

import numpy as np
from jsonschema import Draft202012Validator
from PIL import Image

from app.composer.storage import location
from app.core.errors import JrError

CONTRACTS = Path(__file__).resolve().parents[4] / "contracts"
CHECK_SCHEMA = json.loads((CONTRACTS / "channels/channel-check.v1.schema.json").read_text())
RESULT_VALIDATOR = Draft202012Validator({"$defs": CHECK_SCHEMA["$defs"], "$ref": "#/$defs/result"})
ENVELOPE_VALIDATOR = Draft202012Validator(CHECK_SCHEMA)


class MemComposerStorage:
    """Composer blobs keyed by the tenant-resolved location (other tenants are not found)."""

    def __init__(self) -> None:
        self.blobs: dict[tuple[str, str], bytes] = {}

    async def put(self, ctx, ref: str, data: bytes, *, ai: bool) -> None:  # noqa: ARG002
        loc = location(ctx, ref)
        self.blobs[(loc.container, loc.blob_name)] = data

    async def read(self, ctx, ref: str) -> bytes:
        loc = location(ctx, ref)
        try:
            return self.blobs[(loc.container, loc.blob_name)]
        except KeyError as exc:
            raise JrError("NOT_FOUND") from exc


def encode(img: Image.Image, fmt: str = "jpg", **save: Any) -> bytes:
    buf = io.BytesIO()
    if fmt == "png":
        img.save(buf, "PNG", **save)
    else:
        img.convert("RGB").save(buf, "JPEG", quality=save.pop("quality", 90), **save)
    return buf.getvalue()


def plain(size: tuple[int, int] = (1200, 1200), color=(255, 255, 255)) -> Image.Image:
    return Image.new("RGB", size, color)


def noise(size: tuple[int, int], seed: int = 1) -> Image.Image:
    rng = np.random.default_rng(seed)
    return Image.fromarray(rng.integers(0, 256, (size[1], size[0], 3), dtype=np.uint8))


def cutout(size: tuple[int, int] = (400, 400), seed: int = 3) -> Image.Image:
    """Textured opaque ellipse on transparency (a stand-in product cutout)."""
    rgba = noise(size, seed).convert("RGBA")
    alpha = Image.new("L", size, 0)
    from PIL import ImageDraw

    ImageDraw.Draw(alpha).ellipse((0, 0, size[0] - 1, size[1] - 1), fill=255)
    rgba.putalpha(alpha)
    return rgba
