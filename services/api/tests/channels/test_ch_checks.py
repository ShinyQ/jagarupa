"""CH fixture suite (T050): one passing and one failing fixture per code-decided CH rule, every
result validated against contracts/channels/channel-check.v1 (result def)."""

from __future__ import annotations

from collections.abc import Callable

import cv2
import imagehash
import numpy as np
import pytest
from PIL import Image, ImageCms, ImageDraw

from app.channels.catalog import catalog
from app.channels.checks import CheckSubject, OcrLine, envelope, evaluate
from tests.channels.doubles import (
    ENVELOPE_VALIDATOR,
    RESULT_VALIDATOR,
    cutout,
    encode,
    noise,
    plain,
)

CAT = catalog()
IG = (1080, 1350)
XMP_AI = (
    b'<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
    b'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description '
    b'xmlns:Iptc4xmpExt="http://iptc.org/std/Iptc4xmpExt/2008-02-29/" '
    b'Iptc4xmpExt:DigitalSourceType="http://cv.iptc.org/newscodes/digitalsourcetype/'
    b'trainedAlgorithmicMedia"/></rdf:RDF></x:xmpmeta>'
)


def subj(img: Image.Image | None = None, fmt: str = "jpg", data: bytes | None = None, **kw):
    img = img or plain()
    data = encode(img, fmt) if data is None else data
    return CheckSubject(
        width=img.width,
        height=img.height,
        bytes=len(data),
        format=fmt,
        data=data,
        image=img.convert("RGB"),
        **kw,
    )


def ocr(*lines: tuple[str, list[float]]) -> list[OcrLine]:
    return [OcrLine(text=t, box=b) for t, b in lines]


def run(pack: str, rule: str, subject: CheckSubject, *, only_code: bool = True) -> dict:
    [result] = evaluate(CAT, CAT.get(pack), subject, rule_ids=[rule], only_code=only_code)
    body = result.dump()
    RESULT_VALIDATOR.validate(body)
    return body


def framed() -> Image.Image:
    img = plain()
    ImageDraw.Draw(img).rectangle((0, 0, 1199, 1199), outline=(0, 0, 0), width=10)
    return img


def with_qr() -> Image.Image:
    code = cv2.QRCodeEncoder.create().encode("https://example.com/toko")
    qr = Image.fromarray(code).resize((290, 290), Image.Resampling.NEAREST).convert("RGB")
    img = plain()
    img.paste(qr, (455, 455))
    return img


def packshot(ref: Image.Image) -> tuple[Image.Image, list[float]]:
    img = plain()
    img.paste(ref, (400, 400), ref)
    return img, [1 / 3, 1 / 3, 1 / 3, 1 / 3]


def smooth_cutout(flip: bool = False) -> Image.Image:
    y, x = np.mgrid[0:400, 0:400]
    base = np.stack([x * 0.6, y * 0.6, (x + y) * 0.3], axis=-1)
    stripes = ((np.sin(x / 12.0) + 1) * 40)[..., None]
    arr = np.clip(base + stripes, 0, 255).astype(np.uint8)
    if flip:
        arr = arr[::-1, ::-1]
    rgba = Image.fromarray(arr).convert("RGBA")
    rgba.putalpha(cutout().getchannel("A"))
    return rgba


def red_variant() -> Image.Image:
    img = plain()
    ImageDraw.Draw(img).ellipse((300, 300, 900, 900), fill=(220, 20, 30))
    return img


def exif_camera() -> bytes:
    exif = Image.Exif()
    exif[0x010F] = "PhoneMaker"
    return encode(plain(IG), "jpg", exif=exif.tobytes(), xmp=XMP_AI)


def xyz_icc() -> bytes:
    profile = ImageCms.ImageCmsProfile(ImageCms.createProfile("XYZ"))
    return encode(plain(IG), "jpg", icc_profile=profile.tobytes())


def oversized() -> CheckSubject:
    s = subj(plain((1000, 1000)))
    s.bytes = 300 * 1024  # a 300 KB file on a 200 KB pack
    return s


PRODUCT = [0.2, 0.2, 0.6, 0.6]
HEAD = {"role": "headline", "box": [0.1, 0.1, 0.8, 0.1], "text": "Keripik pedas"}
_SMOOTH_IMG, _SMOOTH_BOX = packshot(smooth_cutout())

# rule -> (pack, passing subject factory, failing subject factory)
CASES: dict[str, tuple[str, Callable[[], CheckSubject], Callable[[], CheckSubject]]] = {
    "CH-001": ("shopee_main", lambda: subj(), lambda: subj(plain((1000, 1000)))),
    "CH-002": (
        "tokopedia_main",
        lambda: subj(source_upscale=1.1),
        lambda: subj(source_upscale=1.5),
    ),
    "CH-003": ("grabfood_menu", lambda: subj(plain((1000, 1000))), lambda: subj(quality_used=50)),
    "CH-004": ("ig_feed_4x5", lambda: subj(plain(IG)), lambda: subj(plain(IG), fmt="png")),
    "CH-005": (
        "tokopedia_main",
        lambda: subj(product_box=PRODUCT, ocr=ocr(("LABEL", [0.3, 0.3, 0.2, 0.05]))),
        lambda: subj(product_box=PRODUCT, ocr=ocr(("PROMO", [0.0, 0.9, 0.5, 0.05]))),
    ),
    "CH-006": ("tokopedia_main", lambda: subj(overlay_log=[]), lambda: subj(framed())),
    "CH-007": ("tokopedia_main", lambda: subj(), lambda: subj(plain(color=(245, 245, 245)))),
    "CH-008": (
        "shopee_main",
        lambda: subj(product_box=[0.35, 0.1, 0.3, 0.8]),  # tall bottle: 80% long side
        lambda: subj(product_box=[0.02, 0.02, 0.96, 0.96]),  # 96% long side, no margin
    ),
    "CH-010": (
        "ig_feed_4x5",
        lambda: subj(plain(IG), ocr=ocr(("Pesan sekarang", [0.1, 0.8, 0.4, 0.05]))),
        lambda: subj(plain(IG), ocr=ocr(("WA 0812-3456-7890", [0.1, 0.9, 0.4, 0.04]))),
    ),
    "CH-011": ("shopee_gallery", lambda: subj(), lambda: subj(with_qr())),
    "CH-012": (
        "ig_feed_4x5",
        lambda: subj(plain(IG), ocr=ocr(("Follow Instagram kami", [0.1, 0.9, 0.5, 0.04]))),
        lambda: subj(plain(IG), ocr=ocr(("Juga ada di Shopee", [0.1, 0.9, 0.5, 0.04]))),
    ),
    "CH-013": (
        "shopee_gallery",
        lambda: subj(ocr=ocr(("Renyah dan gurih", [0.1, 0.1, 0.5, 0.05]))),
        lambda: subj(ocr=ocr(("STAR SELLER", [0.1, 0.1, 0.5, 0.05]))),
    ),
    "CH-014": (
        "ig_feed_4x5",
        lambda: subj(plain(IG), ocr=ocr(("Keripik", [0.1, 0.1, 0.8, 0.1]))),
        lambda: subj(plain(IG), ocr=ocr(("Keripik", [0.1, 0.1, 0.8, 0.5]))),
    ),
    "CH-015": (
        "ig_feed_4x5",
        lambda: subj(plain(IG), layout=[HEAD]),
        lambda: subj(plain(IG), layout=[{**HEAD, "box": [0.02, 0.1, 0.8, 0.1]}]),
    ),
    "CH-016": (
        "ig_feed_4x5",
        lambda: subj(plain(IG), layout=[HEAD]),
        lambda: subj(plain(IG), layout=[HEAD, {"role": "logo", "box": [0.0, 0.3, 0.1, 0.05]}]),
    ),
    "CH-017": (
        "google_product",
        lambda: subj(plain((1500, 1500)), ocr=ocr(("Keripik Sambal", [0.1, 0.1, 0.5, 0.05]))),
        lambda: subj(plain((1500, 1500)), ocr=ocr(("Diskon 50%", [0.1, 0.1, 0.5, 0.05]))),
    ),
    "CH-018": (
        "ig_feed_4x5",
        lambda: subj(plain(IG), data=encode(plain(IG), xmp=XMP_AI), generation_mode="generate"),
        lambda: subj(plain(IG), generation_mode="generate"),
    ),
    "CH-019": (
        "shopeefood_menu",
        lambda: subj(
            plain((720, 720)), lineage={"rawGenerationIds": [], "operations": ["crop", "encode"]}
        ),
        lambda: subj(
            plain((720, 720)), lineage={"rawGenerationIds": [], "operations": ["crop", "lut"]}
        ),
    ),
    "CH-020": (
        "tokopedia_main",
        lambda: subj(_SMOOTH_IMG, product_box=_SMOOTH_BOX, cutout_reference=smooth_cutout()),
        lambda: subj(
            _SMOOTH_IMG, product_box=_SMOOTH_BOX, cutout_reference=smooth_cutout(flip=True)
        ),
    ),
    "CH-021": (
        "tts_gallery",
        lambda: subj(layout=[{"role": "ai_label", "box": [0.7, 0.9, 0.2, 0.03]}]),
        lambda: subj(layout=[HEAD]),
    ),
    "CH-022": (
        "gofood_menu",
        lambda: subj(plain((1200, 900), (128, 110, 90))),
        lambda: subj(plain((1200, 900))),
    ),
    "CH-024": (
        "ig_feed_4x5",
        lambda: subj(plain(IG), ocr=ocr(("Promo spesial hari ini", [0.1, 0.1, 0.5, 0.05]))),
        lambda: subj(plain(IG), ocr=ocr(("限时优惠", [0.1, 0.1, 0.5, 0.05]))),
    ),
    "CH-025": (
        "tts_gallery",
        lambda: subj(listing_count=5),
        lambda: subj(listing_hashes=[str(imagehash.phash(plain()))]),
    ),
    "CH-026": (
        "shopee_variant",
        lambda: subj(red_variant(), product_box=[0.25, 0.25, 0.5, 0.5], variant_hex="#DC141E"),
        lambda: subj(red_variant(), product_box=[0.25, 0.25, 0.5, 0.5], variant_hex="#1E40DC"),
    ),
    "CH-027": (
        "ig_feed_4x5",
        lambda: subj(plain(IG)),
        lambda: subj(plain(IG), fmt="png"),
    ),
}


def test_every_code_decided_rule_has_fixtures():
    code_rules = {r for r, c in CAT.checks.items() if c.method != "vision"}
    assert code_rules == set(CASES)


@pytest.mark.parametrize("rule", sorted(CASES))
def test_positive_fixture_passes(rule: str):
    pack, good, _ = CASES[rule]
    body = run(pack, rule, good())
    assert body["status"] == "pass", body
    assert body["messageKey"] == "channels.check.status.pass"


@pytest.mark.parametrize("rule", sorted(CASES))
def test_negative_fixture_fails(rule: str):
    pack, _, bad = CASES[rule]
    body = run(pack, rule, bad())
    assert body["status"] == "fail", body
    check = CAT.checks[rule]
    assert body["messageKey"] == check.sellerKey
    assert body["severity"] == check.severity_for(CAT.get(pack))
    assert body["fix"] == check.fix and body["targetAgent"] == check.target


@pytest.mark.parametrize(
    ("pack", "rule", "subject", "detail"),
    [
        ("shopee_main", "CH-002", lambda: subj(plain((400, 400))), "min_width"),
        ("grabfood_menu", "CH-003", oversized, "bytes"),
        ("tokopedia_main", "CH-004", lambda: subj(data=encode(plain(), "png")), "extension"),
        ("ig_feed_4x5", "CH-004", lambda: subj(plain(IG), data=xyz_icc()), "color_space"),
        ("tokopedia_main", "CH-006", lambda: subj(overlay_log=["badge"]), "layer"),
        ("shopee_main", "CH-008", lambda: subj(product_box=[0.3, 0.3, 0.4, 0.5]), None),
        ("shopee_main", "CH-007", lambda: subj(noise((1200, 1200))), "plain_neutral"),
        (
            "ig_feed_4x5",
            "CH-010",
            lambda: subj(plain(IG), ocr=ocr(("@warung_sari", [0, 0, 1, 1]))),
            "handle",
        ),
        (
            "ig_feed_4x5",
            "CH-018",
            lambda: subj(plain(IG), data=exif_camera(), generation_mode="generate"),
            "forbidden_metadata",
        ),
        (
            "shopeefood_menu",
            "CH-019",
            lambda: subj(plain((720, 720)), lineage={"rawGenerationIds": ["gen-1"]}),
            "generated",
        ),
        ("tts_gallery", "CH-025", lambda: subj(listing_count=2), "min_count"),
    ],
)
def test_more_failure_modes(pack, rule, subject, detail):
    body = run(pack, rule, subject())
    assert body["status"] == "fail", body
    if detail:
        assert body["params"]["kind"] == detail


def test_missing_inputs_are_not_evaluated_never_pass():
    s = CheckSubject(width=1200, height=1200, bytes=1000, format="jpg")
    bodies = {b.ruleId: b.dump() for b in evaluate(CAT, CAT.get("tokopedia_main"), s)}
    assert bodies["CH-005"]["reason"] == "ocr_unavailable"
    assert bodies["CH-007"]["reason"] == "input_missing"
    assert bodies["CH-018"]["reason"] == "lineage_unavailable"
    assert bodies["CH-020"]["reason"] == "lineage_unavailable"
    assert all(b["status"] != "pass" for k, b in bodies.items() if k in {"CH-005", "CH-007"})


def test_not_applicable_cases():
    assert run("ig_feed_3x4", "CH-027", subj(plain((1080, 1440))))["status"] == "not_applicable"
    body = run("ig_feed_4x5", "CH-018", subj(plain(IG), generation_mode="cutout_on_white"))
    assert body["status"] == "not_applicable"
    assert run("ig_feed_4x5", "CH-005", subj(plain(IG)))["reason"] == "not_activated"
    assert run("shopee_main", "CH-025", subj())["reason"] == "not_activated"


def test_vision_parts_are_delegated_and_never_override_code():
    pack = CAT.get("tokopedia_main")
    clean = subj(layout=[], ocr=[], overlay_log=[], product_box=PRODUCT)
    results = {r.ruleId: r.dump() for r in evaluate(CAT, pack, clean)}
    for rule in ("CH-005", "CH-006", "CH-009", "CH-012", "CH-013", "CH-023"):
        assert results[rule]["status"] == "delegated", rule
        assert results[rule]["reason"] == "vision_delegated"
        assert results[rule]["visionInstruction"]
    dirty = subj(product_box=PRODUCT, ocr=ocr(("PROMO", [0.0, 0.9, 0.5, 0.05])), overlay_log=[])
    [ch005] = evaluate(CAT, pack, dirty, rule_ids=["CH-005"])
    assert ch005.status == "fail" and ch005.visionInstruction is None
    envelope_doc = envelope(CAT, pack, list(evaluate(CAT, pack, clean)))
    ENVELOPE_VALIDATOR.validate(envelope_doc)


def test_preflight_runs_code_parts_only():
    results = evaluate(CAT, CAT.get("tokopedia_main"), subj(layout=[], ocr=[]), only_code=True)
    ids = {r.ruleId for r in results}
    assert "CH-009" not in ids and "CH-023" not in ids
    assert all(r.status != "delegated" for r in results)
    assert all(r.method in ("code", "code_vision") for r in results)
