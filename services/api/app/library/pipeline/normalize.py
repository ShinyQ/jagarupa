"""Normalize (T028, research R4): decode (HEIC via pillow-heif), apply orientation, convert to
sRGB, write a working copy (max `images.workingLongEdge`, JPEG q90 or PNG with alpha) and a WebP
thumbnail (`images.thumbLongEdge`, q80), both without EXIF, to container `library`."""

from __future__ import annotations

import io
import logging
from typing import TYPE_CHECKING

from PIL import Image, ImageCms, ImageOps

from app.library.pipeline.state import AssetFailed, AssetWork

if TYPE_CHECKING:
    from app.library.ports import LibraryDeps
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)
Image.MAX_IMAGE_PIXELS = 64_000_000
_heif_registered = False


def _register_heif() -> None:
    global _heif_registered
    if not _heif_registered:
        from pillow_heif import register_heif_opener

        register_heif_opener()
        _heif_registered = True


def _has_alpha(img: Image.Image) -> bool:
    if img.mode in ("RGBA", "LA", "PA") or "transparency" in img.info:
        rgba = img.convert("RGBA")
        low, _ = rgba.getchannel("A").getextrema()
        return low < 255
    return False


def to_srgb(img: Image.Image) -> Image.Image:
    """RGB or RGBA in sRGB; embedded ICC profiles are converted, not dropped."""
    alpha = _has_alpha(img)
    icc = img.info.get("icc_profile")
    if icc and img.mode in ("RGB", "RGBA", "CMYK"):
        try:
            src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            dst = ImageCms.createProfile("sRGB")
            out_mode = "RGBA" if img.mode == "RGBA" else "RGB"
            converted = ImageCms.profileToProfile(img, src, dst, outputMode=out_mode)
            if converted is not None:
                img = converted
        except (ImageCms.PyCMSError, OSError, ValueError):
            logger.info("ICC conversion skipped (unreadable profile)")
    out = img.convert("RGBA" if alpha else "RGB")
    out.info.pop("icc_profile", None)
    out.info.pop("exif", None)
    return out


def decode(data: bytes) -> tuple[Image.Image, tuple[int, int]]:
    """Decoded, oriented sRGB image and its oriented full-resolution size."""
    _register_heif()
    try:
        with Image.open(io.BytesIO(data)) as raw:
            raw.load()
            oriented = ImageOps.exif_transpose(raw) or raw
            img = to_srgb(oriented)
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise AssetFailed("decode_failed", "normalize") from exc
    return img, img.size


def resized(img: Image.Image, long_edge: int) -> Image.Image:
    if max(img.size) <= long_edge:
        return img.copy()
    out = img.copy()
    out.thumbnail((long_edge, long_edge), Image.Resampling.LANCZOS)
    return out


def encode_jpeg(img: Image.Image, quality: int) -> bytes:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, "JPEG", quality=quality, optimize=True)
    return buf.getvalue()


def encode_working(img: Image.Image) -> tuple[bytes, str, str]:
    """(bytes, mime, file name) for the working copy; PNG only when there is alpha."""
    if img.mode == "RGBA":
        buf = io.BytesIO()
        img.save(buf, "PNG", optimize=True)
        return buf.getvalue(), "image/png", "working.png"
    return encode_jpeg(img, 90), "image/jpeg", "working.jpg"


def encode_thumb(img: Image.Image, long_edge: int) -> bytes:
    buf = io.BytesIO()
    resized(img, long_edge).save(buf, "WEBP", quality=80, method=4)
    return buf.getvalue()


async def normalize(deps: LibraryDeps, ctx: TenantContext, work: AssetWork) -> None:
    asset = work.asset
    if asset.files.original is None:
        raise AssetFailed("upload_incomplete", "normalize")
    try:
        data = await deps.blobs.get(ctx, asset.files.original)
    except Exception as exc:
        raise AssetFailed("original_unavailable", "normalize") from exc
    img, size = decode(data)
    working = resized(img, deps.config.images.workingLongEdge)
    body, mime, name = encode_working(working)
    thumb = encode_thumb(working, deps.config.images.thumbLongEdge)
    base = f"library/{asset.id}"
    asset.files.working = await deps.blobs.put(ctx, "library", f"{base}/{name}", body, mime)
    asset.files.thumb = await deps.blobs.put(
        ctx, "library", f"{base}/thumb.webp", thumb, "image/webp"
    )
    if asset.files.working.width is None:
        asset.files.working.width, asset.files.working.height = working.size
    asset.fingerprint.width, asset.fingerprint.height = size
    work.image = working
    work.original_size = size
    work.working_jpeg = body if mime == "image/jpeg" else encode_jpeg(working, 90)
