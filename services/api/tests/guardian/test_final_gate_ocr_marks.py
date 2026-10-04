"""Final gate OCR preparation (research R8 note 2026-10-04 in feature 009): the AI label read with
the sans-serif I as l still satisfies AI-01, and the placed logo wordmark is not stray text.

Regression: run r-01M42RAZGT4X8QHY04V9TAEAVS (wa_status_9x16) OCR read "Dibuat dengan Al" and the
logo "Bu Sari", giving AI-01 and SLP-C07 BLOCKERs on a correct composition."""

from __future__ import annotations

import pytest

from app.guardian.checks.base import OcrWord
from app.guardian.checks.code.ocr_marks import fold, outside_marks, reconcile_disclaimers
from tests.guardian.doubles import FakeRead
from tests.guardian.test_final_gate import HEADLINE, asset, compose, gate, words
from tests.guardian.test_slop_gate import brand, ctx

LABEL = "Dibuat dengan AI"
AI_ASSET = {
    "requiredDisclaimers": [{"ruleId": "AI-01", "text": LABEL}],
    "layout": [
        {"role": "headline", "box": [0.1, 0.05, 0.8, 0.1], "fontPx": 32, "contrast": 7.0},
        {"role": "disclaimer", "box": [0.1, 0.88, 0.4, 0.05], "fontPx": 22, "contrast": 12.0},
    ],
}


@pytest.fixture(autouse=True)
def _rules():
    from app.campaign import hooks
    from app.campaign.hooks.rules import DefaultRules

    hooks.set_default("rules", DefaultRules())
    yield
    hooks.reset()


def test_fold_and_reconcile_only_touch_the_disclaimer_run():
    assert fold("Al") == fold("AI") == "ai"
    found = words(("Dibuat dengan Al", 0.9), ("Al Fatih", 0.5))
    out = reconcile_disclaimers(found, [LABEL])
    assert [w.text for w in out] == ["Dibuat", "dengan", "AI", "Al", "Fatih"]
    assert reconcile_disclaimers(found, []) is found


def test_outside_marks_drops_words_centered_in_a_mark():
    found = [
        OcrWord("Bu", 0.99, (0.07, 0.13, 0.02, 0.01)),
        OcrWord("Promo", 0.99, (0.5, 0.5, 0.1, 0.04)),
    ]
    assert [w.text for w in outside_marks(found, [(0.05, 0.1, 0.11, 0.06)])] == ["Promo"]


async def test_ai_label_read_as_al_satisfies_ai_01():
    impl, store, _ = gate(FakeRead(words((HEADLINE, 0.06), ("Dibuat dengan Al", 0.89))))
    verdict = await impl.evaluate(ctx(), compose(store, [asset(**AI_ASSET)]), brand())
    assert not [f for f in verdict.findings if f.ruleId in ("AI-01", "SLP-C07")]


async def test_wrong_ai_label_still_fails_ai_01():
    impl, store, _ = gate(FakeRead(words((HEADLINE, 0.06), ("Dibuat oleh Al", 0.89))))
    verdict = await impl.evaluate(ctx(), compose(store, [asset(**AI_ASSET)]), brand())
    missing = [f for f in verdict.findings if f.ruleId == "AI-01"]
    assert missing and missing[0].severity == "BLOCKER"


async def test_logo_wordmark_is_not_stray_text():
    logo = [0.05, 0.45, 0.4, 0.15]
    a = asset(
        logoBox=logo,
        layout=[
            {"role": "headline", "box": [0.1, 0.05, 0.8, 0.1], "fontPx": 32, "contrast": 7.0},
            {"role": "logo", "box": logo},
        ],
    )
    impl, store, _ = gate(FakeRead(words((HEADLINE, 0.06), ("Bu Sari", 0.5))))
    verdict = await impl.evaluate(ctx(), compose(store, [a]), brand())
    assert not [f for f in verdict.findings if f.ruleId == "SLP-C07"]
    impl, store, _ = gate(FakeRead(words((HEADLINE, 0.06), ("Bu Sari", 0.7))))
    verdict = await impl.evaluate(ctx(), compose(store, [a]), brand())
    assert [f for f in verdict.findings if f.ruleId == "SLP-C07"]


async def test_ai_label_after_a_line_ending_in_a_full_stop_satisfies_ai_01():
    """Run 1 and 2 CTAs end with "ya." or "kami.": joining lines before normalizing glued the
    full stop onto "Dibuat", so the label word was never found."""
    found = words((HEADLINE, 0.06), ("Tanya lewat WA, ya.", 0.8), (LABEL, 0.9))
    impl, store, _ = gate(FakeRead(found))
    verdict = await impl.evaluate(ctx(), compose(store, [asset(**AI_ASSET)]), brand())
    assert not [f for f in verdict.findings if f.ruleId == "AI-01"]
