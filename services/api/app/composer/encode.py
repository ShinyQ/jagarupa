"""Encoding and provenance metadata (T026, FR-031 to FR-035, research R12, R13).

Files are written from pixel data only (no EXIF copied: GPS, camera, owner and thumbnails are gone
by construction), in sRGB, JPEG by default with a quality binary search from 90 down to 60 to fit
the pack cap. Files with generated pixels carry XMP IPTC `DigitalSourceType` and a lineage reference
(no URLs, no tenant ids); Mode A and real-photo files carry no AI marker. Metadata is read back.
"""

from __future__ import annotations

import hashlib
import io
import re
from dataclasses import dataclass, field

from PIL import Image, ImageCms

IPTC_BASE = "http://cv.iptc.org/newscodes/digitalsourcetype/"
FORBIDDEN_EXIF = {
    "gps": (0x8825,),
    "camera_exif": (0x010F, 0x0110, 0xA431, 0xA434),
    "owner_name": (0xA430, 0x013B),
}


@dataclass
class Encoded:
    data: bytes
    format: str
    quality: int | None
    over_cap: bool
    content_hash: str
    metadata: dict[str, object] = field(default_factory=dict)


def to_srgb(image: Image.Image) -> Image.Image:
    icc = image.info.get("icc_profile")
    rgb = image.convert("RGB") if image.mode != "RGB" else image
    if not icc:
        return rgb
    try:
        src = ImageCms.ImageCmsProfile(io.BytesIO(icc))
        out = ImageCms.profileToProfile(rgb, src, ImageCms.createProfile("sRGB"), outputMode="RGB")
        return out or rgb
    except (ImageCms.PyCMSError, OSError):
        return rgb


def xmp_packet(source_type: str, lineage_ref: str) -> bytes:
    return (
        '<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>'
        '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
        'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
        '<rdf:Description rdf:about="" '
        'xmlns:Iptc4xmpExt="http://iptc.org/std/Iptc4xmpExt/2008-02-29/" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" '
        'xmlns:xmpMM="http://ns.adobe.com/xap/1.0/mm/">'
        f"<Iptc4xmpExt:DigitalSourceType>{IPTC_BASE}{source_type}</Iptc4xmpExt:DigitalSourceType>"
        '<dc:description><rdf:Alt><rdf:li xml:lang="x-default">AI generated image composed by '
        "JagaRupa</rdf:li></rdf:Alt></dc:description>"
        f"<xmpMM:DerivedFrom>jagarupa:lineage:{lineage_ref}</xmpMM:DerivedFrom>"
        '</rdf:Description></rdf:RDF></x:xmpmeta><?xpacket end="w"?>'
    ).encode()


def _save(
    image: Image.Image, fmt: str, quality: int, xmp: bytes | None, progressive: bool
) -> bytes:
    buf = io.BytesIO()
    kwargs: dict[str, object] = {}
    if xmp is not None:
        kwargs["xmp"] = xmp
    if fmt == "png":
        image.save(buf, "PNG", optimize=True, **kwargs)
    else:
        image.save(
            buf,
            "JPEG",
            quality=quality,
            optimize=True,
            progressive=progressive,
            subsampling=2,
            **kwargs,
        )
    return buf.getvalue()


def read_back(data: bytes) -> dict[str, object]:
    """{digitalSourceType, xmpWritten, forbiddenFound} from the written bytes."""
    with Image.open(io.BytesIO(data)) as im:
        raw = im.info.get("xmp") or im.info.get("XML:com.adobe.xmp") or b""
        exif = im.getexif()
    text = raw.decode("utf-8", "ignore") if isinstance(raw, bytes) else str(raw)
    match = re.search(r"digitalsourcetype/([A-Za-z]+)", text)
    forbidden = [
        name
        for name, tags in FORBIDDEN_EXIF.items()
        if any(tag in exif for tag in tags) or (name == "gps" and exif.get_ifd(0x8825))
    ]
    if 0x0201 in exif or exif.get_ifd(0x0201):
        forbidden.append("thumbnail")
    return {
        "digitalSourceType": match.group(1) if match else "none",
        "xmpWritten": bool(match),
        "forbiddenFound": forbidden,
    }


def encode(
    image: Image.Image,
    *,
    formats: tuple[str, ...],
    cap_kb: int,
    quality_range: tuple[int, int],
    max_encodes: int,
    progressive_below_kb: int,
    source_type: str | None,
    lineage_ref: str,
) -> Encoded:
    """`source_type` is `compositeSynthetic`, `trainedAlgorithmicMedia` or None (no AI marker)."""
    rgb = to_srgb(image)
    fmt = "png" if formats and formats[0] == "png" else "jpg"
    xmp = xmp_packet(source_type, lineage_ref) if source_type else None
    cap = cap_kb * 1024
    if fmt == "png":
        data = _save(rgb, "png", 0, xmp, False)
        if len(data) <= cap:
            return _done(data, "png", None, False)
        fmt = "jpg"
    hi, lo = quality_range[0], quality_range[1]
    # Progressive 4:2:0 from the first attempt under 1 MB caps; larger caps start baseline and
    # switch to progressive only when quality 60 is still over the cap.
    progressive = cap_kb <= progressive_below_kb
    data = _save(rgb, "jpg", hi, xmp, progressive)
    encodes = 1
    if len(data) <= cap:
        return _done(data, "jpg", hi, False)
    low_data = _save(rgb, "jpg", lo, xmp, progressive)
    encodes += 1
    if len(low_data) > cap and not progressive:
        progressive = True
        low_data = _save(rgb, "jpg", lo, xmp, progressive)
        encodes += 1
    if len(low_data) > cap:
        return _done(low_data, "jpg", lo, True)
    best = (lo, low_data)
    a, b = lo, hi
    while encodes < max_encodes and b - a > 1:
        mid = (a + b) // 2
        trial = _save(rgb, "jpg", mid, xmp, progressive)
        encodes += 1
        if len(trial) <= cap:
            best, a = (mid, trial), mid
        else:
            b = mid
    return _done(best[1], "jpg", best[0], False)


def _done(data: bytes, fmt: str, quality: int | None, over: bool) -> Encoded:
    return Encoded(
        data=data,
        format=fmt,
        quality=quality,
        over_cap=over,
        content_hash=hashlib.sha256(data).hexdigest(),
        metadata=read_back(data),
    )
