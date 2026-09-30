"""Copy checks (T066, FR-053, FR-054)."""

from __future__ import annotations

from typing import Any

import pytest

from app.campaign.copy_checks import check_copy, count_emoji, seed_banned

FACTS = ["keripik singkong pedas", "tanpa pengawet", "dikirim dari Bekasi"]
LIMITS = {"captionWords": 60, "exclamations": 1, "hashtagsMax": 5}


def good() -> dict[str, Any]:
    return {
        "headline": "Keripik singkong pedas, renyah tiap gigitan",
        "caption": (
            "Keripik singkong pedas buatan rumah, tanpa pengawet. Dikirim dari Bekasi setiap pagi, "
            "harga {harga} selama {periode}. Pesan sekarang ya kak \U0001f60b"
        ),
        "cta": "Pesan lewat WhatsApp",
        "hashtags": ["#keripikpedas", "#umkmbekasi"],
        "placeholders": ["harga", "periode"],
    }


def run(variant: dict[str, Any], **kw: Any):
    args: dict[str, Any] = {
        "facts": FACTS,
        "banned": seed_banned("id"),
        "brand_banned": [],
        "limits": LIMITS,
        "emoji_budget": 1,
        "sapaan": "kak",
        "lang": "id",
    }
    args.update(kw)
    return check_copy(variant, **args)


def test_good_copy_passes() -> None:
    res = run(good())
    assert res.ok, res.violations
    doc = res.as_doc()
    assert doc["emDash"] == 0 and doc["exclamations"] == 0 and doc["emoji"] == 1
    assert len(doc["factsFound"]) == 3
    assert set(doc) == {"bannedPhrases", "emDash", "exclamations", "words", "emoji", "factsFound"}


def with_caption(extra: str) -> dict[str, Any]:
    v = good()
    v["caption"] = v["caption"] + " " + extra
    return v


CASES: list[tuple[str, dict[str, Any], dict[str, Any], str]] = [
    (
        "seed banned id",
        with_caption("Rasakan pengalaman baru."),
        {},
        "banned_phrase:rasakan pengalaman",
    ),
    (
        "seed banned en",
        {**good(), "cta": "Elevate your snack time"},
        {"banned": seed_banned("en"), "lang": "en", "sapaan": None},
        "banned_phrase:elevate",
    ),
    (
        "brand banned",
        with_caption("Paling murah."),
        {"brand_banned": ["paling murah"]},
        "banned_phrase:paling murah",
    ),
    ("em dash", with_caption("Renyah \u2014 gurih."), {}, "em_dash"),
    ("en dash as dash", with_caption("Renyah \u2013 gurih."), {}, "en_dash"),
    ("exclamations", with_caption("Enak! Murah!"), {}, "exclamations"),
    ("caption words", with_caption("kata " * 60), {}, "caption_words"),
    ("hashtags", {**good(), "hashtags": [f"#t{i}" for i in range(6)]}, {}, "hashtags"),
    ("emoji budget", with_caption("\U0001f525\U0001f525"), {}, "emoji_budget"),
    (
        "facts missing",
        {**good(), "headline": "Camilan enak", "caption": "Cocok buat nonton bareng kak."},
        {},
        "facts_missing",
    ),
    ("sapaan mismatch", with_caption("Anda pasti suka."), {}, "sapaan_mismatch:anda"),
    ("raw price", with_caption("Cuma Rp15.000."), {}, "raw_price"),
    ("unknown placeholder", with_caption("Stok {stok} bungkus."), {}, "unknown_placeholder:stok"),
]


@pytest.mark.parametrize(("name", "variant", "kw", "code"), CASES, ids=[c[0] for c in CASES])
def test_violation_table(name: str, variant: dict[str, Any], kw: dict[str, Any], code: str) -> None:
    res = run(variant, **kw)
    assert not res.ok
    assert code in res.violations, res.violations


def test_en_dash_numeric_range_allowed() -> None:
    res = run(with_caption("Buka jam 7\u20139 pagi."))
    assert "en_dash" not in res.violations


def test_banned_word_boundary() -> None:
    res = run(good(), brand_banned=["pedas banget"], banned=["unlock"])
    assert res.ok
    res = run(with_caption("Unlocked flavor"), banned=["unlock"])
    assert "banned_phrase:unlock" not in res.violations


def test_sapaan_only_checked_for_bahasa() -> None:
    v = with_caption("Anda pasti suka.")
    assert "sapaan_mismatch:anda" not in run(v, lang="en", banned=[]).violations
    assert "sapaan_mismatch:anda" not in run(v, sapaan=None).violations


def test_count_emoji() -> None:
    assert count_emoji("halo \U0001f60b\U0001f525 kak \u2764") == 3
    assert count_emoji("tanpa emoji, 100% asli") == 0


def test_seed_lists_have_no_em_dash() -> None:
    for lang in ("id", "en"):
        assert seed_banned(lang)
        assert all("\u2014" not in p for p in seed_banned(lang))
