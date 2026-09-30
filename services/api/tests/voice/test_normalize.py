"""T040: code validation of recorded Brief agent outputs (no model calls)."""

from __future__ import annotations

from typing import Any

from app.voice.config import load_voice_config
from app.voice.mapping import MappingInputs
from app.voice.models import BriefMapping
from app.voice.normalize import Defaults, normalize, parse_amounts
from tests.voice.conftest import _field, mapping_output

SKU_A = "sku-01JAGARUPASKU000001"
SKU_B = "sku-01JAGARUPASKU000002"
SKU_OTHER = "sku-01OTHERTENANTSKU0001"
CONFIG = load_voice_config()
WORDS = CONFIG.amount_words


def products(*extra: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "skuClusterId": SKU_A,
            "name": "Keripik Pedas Level 5",
            "cutoutReady": True,
            "halalDisplayAllowed": False,
            "registrations": ["PIRT"],
        },
        *extra,
    ]


def run(text: str, out: dict[str, Any], prods: list[dict] | None = None, **kw: Any):
    inputs = MappingInputs(
        text=text,
        today="2026-12-01",
        products=prods if prods is not None else products(),
        kit_channels=["shopee", "instagram", "whatsapp"],
        channel_ids=["shopee_gallery", "ig_feed_4x5", "wa_status_9x16", "tokopedia_main"],
        goals=["promo", "new_product", "occasion"],
        occasions=["none", "harbolnas_12_12", "payday"],
        promo_types=["none", "percent_discount", "price_cut", "free_shipping", "bundle"],
    )
    return normalize(
        BriefMapping.model_validate(out),
        inputs,
        config=CONFIG,
        defaults=Defaults(channels=["shopee_gallery", "ig_feed_4x5", "wa_status_9x16"]),
        voice_brief_id="vb-01JAGARUPAVOICE00001",
        **kw,
    )


def states(result) -> dict[str, dict]:
    return {s["field"]: s for s in result.field_states}


DEMO = "Bikin promo 12.12 keripik pedas level 5, pakai foto toko saya, tulis bisa bikin langsing"


def demo_out(**kw: Any) -> dict[str, Any]:
    base = mapping_output(
        productCandidates=[{"skuClusterId": SKU_A, "confidence": 0.93, "quote": "keripik pedas"}]
    )
    base.update(kw)
    return base


def test_demo_sentence_maps_with_verbatim_claim_and_defaults():
    result = run(DEMO, demo_out())
    brief = result.proposed_brief
    assert brief["productSkuClusterId"] == SKU_A and brief["occasion"] == "harbolnas_12_12"
    assert brief["claims"] == ["bisa bikin langsing"] and brief["useStorePhotos"] is True
    assert brief["channels"] == ["shopee_gallery", "ig_feed_4x5", "wa_status_9x16"]
    s = states(result)
    assert s["channels"]["status"] == "from_settings" and not s["channels"]["highlight"]
    assert s["normalPriceIdr"]["status"] == "missing"
    assert s["product"]["highlight"] is False


def test_invented_quote_becomes_missing():
    out = demo_out(occasion=_field("payday", quote="pas gajian"))
    result = run(DEMO, out)
    assert "occasion" not in result.proposed_brief
    assert states(result)["occasion"]["status"] == "missing"


def test_foreign_product_id_is_rejected():
    out = demo_out(
        productCandidates=[{"skuClusterId": SKU_OTHER, "confidence": 0.99, "quote": "keripik"}]
    )
    result = run(DEMO, out)
    assert all(c["skuClusterId"] != SKU_OTHER for c in result.product_candidates)
    assert result.proposed_brief.get("productSkuClusterId") in (None, SKU_A)


def test_ambiguous_product_is_highlighted_without_preselect():
    text = "Promo sambal minggu ini"
    prods = [
        {"skuClusterId": SKU_A, "name": "Sambal Bawang", "cutoutReady": True},
        {"skuClusterId": SKU_B, "name": "Sambal Matah", "cutoutReady": True},
    ]
    out = demo_out(
        productCandidates=[
            {"skuClusterId": SKU_A, "confidence": 0.6, "quote": "sambal"},
            {"skuClusterId": SKU_B, "confidence": 0.58, "quote": "sambal"},
        ],
        claims={"status": "missing", "items": []},
        facts={"status": "missing", "items": []},
    )
    result = run(text, out, prods)
    assert "productSkuClusterId" not in result.proposed_brief
    s = states(result)["product"]
    assert s["highlight"] and s["highlightReason"] == "ambiguous"
    assert len(result.product_candidates) == 2


def test_unknown_product_is_missing_and_highlighted():
    out = demo_out(productCandidates=[], claims={"status": "missing", "items": []})
    result = run("Promo rendang kaleng", out)
    s = states(result)["product"]
    assert s["status"] == "missing" and s["highlightReason"] == "missing_required"


def test_amount_words_and_ambiguity():
    assert parse_amounts("dua puluh ribu", WORDS) == [20000]
    assert parse_amounts("20 rebu", WORDS) == [20000]
    assert parse_amounts("goceng", WORDS) == [5000]
    assert parse_amounts("25.000", WORDS) == [25000]
    assert sorted(parse_amounts("dua lima ribu", WORDS)) == [2500, 25000]


def test_prices_and_relative_dates_are_highlighted():
    text = "harga normal dua lima ribu, promo jadi dua puluh ribu sampai tanggal dua belas"
    out = demo_out(
        productCandidates=[],
        claims={"status": "missing", "items": []},
        facts={"status": "missing", "items": []},
        promoType=_field("price_cut", "inferred", 0.8, "promo jadi"),
        normalPriceIdr=_field(25000, quote="dua lima ribu"),
        promoPriceIdr=_field(20000, quote="dua puluh ribu"),
        endDate=_field("2026-12-12", "inferred", 0.8, "sampai tanggal dua belas"),
    )
    result = run(text, out)
    promo = result.proposed_brief["promo"]
    assert promo["normalPriceIdr"] == 25000 and promo["promoPriceIdr"] == 20000
    assert promo["endDate"] == "2026-12-12"
    s = states(result)
    assert s["normalPriceIdr"]["highlightReason"] == "ambiguous"
    assert not s["promoPriceIdr"]["highlight"]
    assert s["endDate"]["highlightReason"] == "inferred"


def test_halal_without_certificate_is_not_usable():
    text = "Promo keripik pedas, pasang logo halal ya"
    out = demo_out(
        claims={"status": "missing", "items": []},
        facts={"status": "missing", "items": []},
        halalMarkRequested=_field(True, quote="pasang logo halal"),
    )
    result = run(text, out)
    assert result.proposed_brief["showHalalMark"] is False
    assert any(n["kind"] == "halal_without_certificate" for n in result.not_usable)


def test_scan_claim_dropped_by_agent_is_restored():
    out = demo_out(claims={"status": "missing", "items": []})
    finding = {"ruleId": "CLM-HEALTH-01", "evidence": {"quote": "bikin langsing"}}
    result = run(DEMO, out, scan_findings=[finding])
    assert result.proposed_brief["claims"] == ["bikin langsing"]


def test_second_product_and_publishing_listed_not_usable():
    text = DEMO + ", sama sambal juga, langsung posting ke Shopee"
    out = demo_out(
        notUsable=[
            {"kind": "second_product", "quote": "sama sambal juga"},
            {"kind": "publishing", "quote": "langsung posting ke Shopee"},
            {"kind": "real_person", "quote": "invented quote"},
        ]
    )
    result = run(text, out)
    kinds = [n["kind"] for n in result.not_usable]
    assert kinds == ["second_product", "publishing"]


def test_typed_value_becomes_suggestion():
    result = run(DEMO, demo_out(), touched={"occasion": "payday"})
    s = states(result)["occasion"]
    assert s["suggestion"] is True and s["highlight"] is False


def test_low_speech_confidence_highlights_quote():
    start = DEMO.index("12.12")
    result = run(DEMO, demo_out(), low_spans=[(start, start + 5)])
    assert states(result)["occasion"]["highlightReason"] == "low_speech_confidence"
