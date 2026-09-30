"""CH-003 file size and quality, CH-004 format, extension and sRGB."""

from __future__ import annotations

import io

from app.channels.checks._base import Env, Outcome, failed, passed
from app.channels.checks.geometry import normalize_ext, sniffed_format


def ch003(env: Env) -> Outcome:
    s = env.subject
    cap_kb = env.catalog.cap_kb(env.pack)
    min_q = int(env.params["minQuality"])
    expected = f"<= {cap_kb} KB, quality >= {min_q}"
    actual = f"{round(s.bytes / 1024)} KB" + (
        f", quality {s.quality_used}" if s.quality_used is not None else ""
    )
    if s.bytes > cap_kb * 1024:
        return failed(expected, actual, kind="bytes")
    if s.quality_used is not None and s.quality_used < min_q:
        return failed(expected, actual, kind="quality")
    return passed(expected, actual)


def ch004(env: Env) -> Outcome:
    s, p = env.subject, env.pack
    declared = normalize_ext(s.format)
    allowed = [normalize_ext(f) for f in p.formats]
    expected = f"{'|'.join(allowed)}, sRGB"
    if declared not in allowed:
        return failed(expected, declared, kind="format")
    content = sniffed_format(s.data, declared)
    if content != declared:
        return failed(expected, f"extension {declared}, content {content}", kind="extension")
    space = color_space(s.data)
    if space is not None and space != "sRGB":
        return failed(expected, f"{declared}, {space}"[:120], kind="color_space")
    return passed(expected, f"{declared}, {space or 'sRGB (untagged)'}")


def color_space(data: bytes | None) -> str | None:
    """`sRGB`, a short non-sRGB description, or None when the file is untagged or unknown.

    Untagged files are read as sRGB by every platform; CMYK and grayscale modes are not sRGB."""
    if not data:
        return None
    from PIL import Image, ImageCms

    try:
        with Image.open(io.BytesIO(data)) as img:
            mode = img.mode
            icc = img.info.get("icc_profile")
    except Exception:  # noqa: BLE001 - an unreadable file is reported by the format check
        return None
    if mode in ("CMYK", "YCCK", "LAB"):
        return mode
    if not icc:
        return None
    try:
        profile = ImageCms.ImageCmsProfile(io.BytesIO(icc))
        desc = (ImageCms.getProfileDescription(profile) or "").strip()
    except Exception:  # noqa: BLE001 - a broken profile is not sRGB
        return "invalid ICC"
    return "sRGB" if "srgb" in desc.lower().replace(" ", "") else (desc or "unknown ICC")


EVALUATORS = {"CH-003": ch003, "CH-004": ch004}
