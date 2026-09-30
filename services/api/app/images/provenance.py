"""Provenance (FR-050 to FR-052, research R10): detect a C2PA manifest without parsing it, mark
working copies with IPTC `DigitalSourceType = trainedAlgorithmicMedia` (XMP), and build the
frozen `image-provenance.v1` summary."""

from __future__ import annotations

import io
import struct
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from PIL.Image import Image

DIGITAL_SOURCE_TYPE = "http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia"
_PNG_SIG = b"\x89PNG\r\n\x1a\n"

XMP_PACKET = (
    '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>'
    '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
    'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
    '<rdf:Description rdf:about="" '
    'xmlns:Iptc4xmpExt="http://iptc.org/std/Iptc4xmpExt/2008-02-29/" '
    'xmlns:dc="http://purl.org/dc/elements/1.1/">'
    f"<Iptc4xmpExt:DigitalSourceType>{DIGITAL_SOURCE_TYPE}</Iptc4xmpExt:DigitalSourceType>"
    '<dc:description><rdf:Alt><rdf:li xml:lang="x-default">AI generated</rdf:li></rdf:Alt>'
    "</dc:description></rdf:Description></rdf:RDF></x:xmpmeta>"
    '<?xpacket end="w"?>'
)


def image_format(data: bytes) -> str:
    if data.startswith(_PNG_SIG):
        return "png"
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return "png"


def _png_has_c2pa(data: bytes) -> bool:
    pos = len(_PNG_SIG)
    while pos + 8 <= len(data):
        (length,) = struct.unpack(">I", data[pos : pos + 4])
        kind = data[pos + 4 : pos + 8]
        if kind == b"caBX":
            return True
        if kind == b"IEND":
            return False
        pos += 12 + length
    return False


def _jpeg_has_c2pa(data: bytes) -> bool:
    pos = 2
    while pos + 4 <= len(data) and data[pos] == 0xFF:
        marker = data[pos + 1]
        if marker in (0xD9, 0xDA):  # end of image or start of scan: no more metadata segments
            return False
        (length,) = struct.unpack(">H", data[pos + 2 : pos + 4])
        segment = data[pos + 4 : pos + 2 + length]
        if marker == 0xEB and b"jumb" in segment and b"c2pa" in segment:
            return True
        pos += 2 + length
    return False


def c2pa_present(data: bytes) -> bool:
    kind = image_format(data)
    if kind == "png":
        return data.startswith(_PNG_SIG) and _png_has_c2pa(data)
    if kind == "jpg":
        return _jpeg_has_c2pa(data)
    return False


def encode_working_copy(image: Image) -> bytes:
    """PNG with the XMP IPTC AI marker (iTXt `XML:com.adobe.xmp`)."""
    from PIL.PngImagePlugin import PngInfo

    info = PngInfo()
    info.add_itxt("XML:com.adobe.xmp", XMP_PACKET)
    out = io.BytesIO()
    if image.mode not in ("RGB", "RGBA"):
        image = image.convert("RGB")
    image.save(out, format="PNG", pnginfo=info, optimize=False)
    return out.getvalue()


def summary(
    *,
    generation_id: str,
    engine_id: str,
    provider: str,
    model: str,
    model_version: str,
    deployment: str,
    region: str,
    operation: str,
    fallback_from: str | None,
    c2pa: bool,
    safety_action: str,
    raw_ref: str,
    created_at: str,
) -> dict[str, Any]:
    return {
        "v": 1,
        "generationId": generation_id,
        "engineId": engine_id,
        "provider": provider,
        "model": model,
        "modelVersion": model_version,
        "deployment": deployment,
        "region": region,
        "operation": operation,
        "fallbackFrom": fallback_from,
        "c2paManifestPresent": c2pa,
        "digitalSourceType": "trainedAlgorithmicMedia",
        "safetyAction": safety_action,
        "rawRef": raw_ref,
        "createdAt": created_at,
    }
