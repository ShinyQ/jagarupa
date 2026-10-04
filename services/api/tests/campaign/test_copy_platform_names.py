"""On-image copy and CH-012 (live run r-01M42RAZGT4X8QHY04V9TAEAVS, 2026-10-04): the CTA "cek
produknya di Shopee" was printed on wa_status_9x16, where CH-012 blocks other platform names, so
the WhatsApp asset could never export. The copywriter now rewrites such headline or CTA text."""

from __future__ import annotations

from types import SimpleNamespace

from app.campaign.executors.copywriter import image_forbidden_names, variant_problems
from app.campaign.hooks.base import CopyRules
from app.campaign.models import CopyVariant

FACTS = ["Keripik singkong pedas level 5", "Kemasan pouch berdiri dengan jendela bening"]


def _state(channels: list[str]) -> SimpleNamespace:
    return SimpleNamespace(
        brand=SimpleNamespace(banned_terms=[], emoji_budget=1, sapaan="Kak"),
        profile=SimpleNamespace(
            copy_limits={"captionWords": 60, "exclamations": 1, "hashtagsMax": 5}
        ),
        brief=SimpleNamespace(
            facts=FACTS,
            channels=channels,
            priceIdr=None,
            promo=None,
            showRegistration="none",
        ),
    )


def _variant(cta: str, caption: str = "") -> CopyVariant:
    return CopyVariant(
        headline="Keripik singkong pedas level 5",
        caption=caption or f"Kak, {FACTS[0]}. {FACTS[1]}.",
        cta=cta,
        hashtags=[],
    )


def _platform_problems(state: SimpleNamespace, variant: CopyVariant) -> list[str]:
    problems, _ = variant_problems(state, variant, CopyRules(), "id")  # type: ignore[arg-type]
    return [p for p in problems if p.startswith("platform_name_on_image")]


def test_a_name_is_forbidden_when_one_selected_channel_does_not_own_it():
    assert "shopee" in image_forbidden_names(["shopee_main", "wa_status_9x16"])
    assert "shopee" not in image_forbidden_names(["shopee_main"])
    assert "whatsapp" not in image_forbidden_names(["wa_status_9x16"])


def test_cta_naming_another_platform_asks_for_a_rewrite():
    state = _state(["shopee_main", "wa_status_9x16"])
    found = _platform_problems(state, _variant("Kak, cek produknya di Shopee, ya."))
    assert found == ["platform_name_on_image:shopee"]
    assert _platform_problems(state, _variant("Kak, cek produknya di toko kami, ya.")) == []


def test_caption_may_name_the_platform():
    state = _state(["shopee_main", "wa_status_9x16"])
    variant = _variant("Tanya kami, ya.", caption=f"Kak, {FACTS[0]}. {FACTS[1]}. Ada di Shopee.")
    assert _platform_problems(state, variant) == []
