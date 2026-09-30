"""CH-018 AI provenance read-back: IPTC `DigitalSourceType` in XMP when the file carries generated
pixels, and no personal EXIF (GPS, camera, owner, thumbnail) left after export."""

from __future__ import annotations

import io
from typing import Any

from app.channels.checks._base import Env, Outcome, failed, missing, not_applicable, passed

AI_SOURCE_TYPES = ("compositeSynthetic", "trainedAlgorithmicMedia")
# EXIF tags per catalog `defaults.stripMetadata` family.
_CAMERA_TAGS = (0x010F, 0x0110, 0xA431, 0xA434, 0xA435)  # Make, Model, serials, lens
_OWNER_TAGS = (0x013B, 0x8298, 0xA430)  # Artist, Copyright, CameraOwnerName


def generated_pixels(env: Env) -> bool | None:
    """True or False from lineage or generation mode; None when unknown (raw bytes)."""
    s = env.subject
    raw = (s.lineage or {}).get("rawGenerationIds")
    if raw:
        return True
    if s.generation_mode == "generate":
        return True
    if s.generation_mode in ("cutout_on_white", "real_photo_only"):
        return False
    if s.lineage is not None:
        return False
    return None


def read_metadata(data: bytes | None) -> dict[str, Any] | None:
    """{digitalSourceType, forbidden[]} read back from the encoded file; None without bytes."""
    if not data:
        return None
    from PIL import Image
    from PIL.ExifTags import IFD

    try:
        with Image.open(io.BytesIO(data)) as img:
            xmp = _flatten(_xmp(img))
            exif = img.getexif()
            tags = {**dict(exif), **dict(exif.get_ifd(IFD.Exif))}
            gps = bool(exif.get_ifd(IFD.GPSInfo))
            thumb = bool(exif.get_ifd(IFD.IFD1))
    except Exception:  # noqa: BLE001 - unreadable files are reported by CH-004
        return {"digitalSourceType": "none", "forbidden": []}
    source = next((t for t in AI_SOURCE_TYPES if t in xmp), "none")
    forbidden = []
    if gps:
        forbidden.append("gps")
    if any(tag in tags for tag in _CAMERA_TAGS):
        forbidden.append("camera_exif")
    if any(tag in tags for tag in _OWNER_TAGS):
        forbidden.append("owner_name")
    if thumb:
        forbidden.append("thumbnail")
    return {"digitalSourceType": source, "forbidden": forbidden}


def _xmp(img: Any) -> Any:
    try:
        return img.getxmp()  # defusedxml backed
    except Exception:  # noqa: BLE001 - no or malformed XMP packet
        return {}


def _flatten(value: Any) -> str:
    if isinstance(value, dict):
        return " ".join(f"{k} {_flatten(v)}" for k, v in value.items())
    if isinstance(value, (list, tuple)):
        return " ".join(_flatten(v) for v in value)
    return str(value)


def ch018(env: Env) -> Outcome:
    s = env.subject
    read = read_metadata(s.data)
    stored = s.metadata or {}
    strip = set(env.catalog.defaults.get("stripMetadata") or [])
    forbidden = sorted(
        strip.intersection(
            [*(read or {}).get("forbidden", []), *(stored.get("forbiddenFound") or [])]
        )
    )
    if forbidden:
        return failed("no personal EXIF", ", ".join(forbidden), kind="forbidden_metadata")
    generated = generated_pixels(env)
    source = (read or {}).get("digitalSourceType") or stored.get("digitalSourceType") or "none"
    expected = "DigitalSourceType " + " or ".join(AI_SOURCE_TYPES)
    if source in AI_SOURCE_TYPES:
        return passed(expected, source)
    if generated is False:
        return not_applicable()
    if generated is None:
        return missing("lineage_unavailable")
    if read is None and not stored:
        return missing("input_missing")
    return failed(expected, "missing", kind="digital_source_type")


EVALUATORS = {"CH-018": ch018}
