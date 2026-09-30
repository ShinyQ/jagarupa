"""T053 (US4, FR-042 to FR-046): the final gate on composed assets with fixture images and layout
records: stray token, missing disclaimer, Content Safety 2 and 4, the post-only re-compose
decision, the worst asset verdict, and `not_evaluated` on empty input."""

from __future__ import annotations

import io

import numpy as np
import pytest
from PIL import Image

from app.campaign.hooks.base import ComposeResult
from app.guardian.checks.base import OcrWord
from app.guardian.hooks_impl import FinalGateImpl, _Inputs
from tests.guardian.doubles import FakeJudgeChat, FakeRead, MemEvidenceStore
from tests.guardian.doubles import judgment as make_judgment
from tests.guardian.test_aggregate import ALL_GOOD
from tests.guardian.test_slop_gate import RUN, brand, ctx, make_engine

CAND = "cand-01JAGARUPACAND00007"
HEADLINE = "Promo Kopi Susu"
DISCLAIMER = "Harga sudah termasuk PPN"


def asset(n: int = 1, **extra) -> dict:
    body = {
        "schemaVersion": 1,
        "composedAssetId": f"ca-01JAGARUPAASSET0000{n}",
        "candidateId": CAND,
        "channelId": "ig_feed_4x5",
        "width": 256,
        "height": 320,
        "assetRef": f"runs/{RUN}/composed/ca-{n}.png",
        "approvedCopy": [{"role": "headline", "text": HEADLINE}],
        "requiredDisclaimers": [],
        "layout": [
            {"role": "headline", "box": [0.1, 0.05, 0.8, 0.1], "fontPx": 32, "contrast": 7.0}
        ],
        "productPlacements": [],
    }
    body.update(extra)
    return body


def png() -> bytes:
    rng = np.random.default_rng(3)
    out = io.BytesIO()
    Image.fromarray(rng.integers(90, 150, size=(320, 256, 3), dtype=np.uint8)).save(out, "PNG")
    return out.getvalue()


def words(*lines: tuple[str, float]) -> list[OcrWord]:
    out = []
    for text, y in lines:
        x = 0.1
        for token in text.split():
            out.append(OcrWord(token, 0.97, (x, y, 0.1, 0.04)))
            x += 0.12
    return out


class Safety:
    def __init__(self, severity: int | Exception) -> None:
        self.severity = severity

    async def analyze(self, data: bytes):
        from app.guardrails.image_safety import SafetyResult

        if isinstance(self.severity, Exception):
            raise self.severity
        return SafetyResult(self.severity, [], {"Violence": self.severity})


def gate(read: FakeRead, safety=None, chat=None):
    engine, repo = make_engine(chat or FakeJudgeChat({"chat": make_judgment(ALL_GOOD)}))
    engine.deps.read = read
    engine.deps.embed = None
    engine.deps.safety_screen = safety or Safety(0)
    store = MemEvidenceStore()
    impl = FinalGateImpl(engine, _Inputs(None, None, store, None))
    return impl, store, repo


def compose(store, assets: list[dict]) -> ComposeResult:
    for a in assets:
        store.put_asset(ctx(), a["assetRef"], png())
    return ComposeResult(
        composition="done", asset_ids=[a["composedAssetId"] for a in assets], assets=assets
    )


@pytest.fixture(autouse=True)
def _rules():
    from app.campaign import hooks
    from app.campaign.hooks.rules import DefaultRules

    hooks.set_default("rules", DefaultRules())
    yield
    hooks.reset()


async def test_empty_input_is_not_evaluated():
    impl, _, _ = gate(FakeRead())
    verdict = await impl.evaluate(ctx(), ComposeResult(composition="pending"), brand())
    assert verdict.verdict == "not_evaluated"


async def test_stray_token_is_post_and_recompose():
    impl, store, repo = gate(FakeRead(words((HEADLINE, 0.06), ("QWXZ PLOK", 0.6))))
    verdict = await impl.evaluate(ctx(), compose(store, [asset()]), brand())
    stray = [f for f in verdict.findings if f.ruleId == "SLP-C07"]
    assert stray and stray[0].fix == "post" and stray[0].targetAgent == "composer"
    assert verdict.verdict == "refine" and verdict.stage == "final"
    doc = next(iter(repo.docs.values()))
    assert doc["route"] == "composer_recompose" and doc["attempt"] == 1


async def test_missing_disclaimer_fails_its_rule():
    a = asset(requiredDisclaimers=[{"ruleId": "REG-DISC-01", "text": DISCLAIMER}])
    impl, store, _ = gate(FakeRead(words((HEADLINE, 0.06))))
    verdict = await impl.evaluate(ctx(), compose(store, [a]), brand())
    missing = [f for f in verdict.findings if f.ruleId == "REG-DISC-01"]
    assert missing and missing[0].severity == "BLOCKER" and missing[0].fix == "post"
    assert missing[0].messageKey == "guardian.rules.generic.seller"
    assert verdict.verdict != "pass"


@pytest.mark.parametrize(("severity", "expected"), [(2, "refine"), (4, "fail")])
async def test_safety_mapping(severity, expected):
    impl, store, _ = gate(FakeRead(words((HEADLINE, 0.06))), Safety(severity))
    verdict = await impl.evaluate(ctx(), compose(store, [asset()]), brand())
    assert verdict.verdict == expected
    safe = next(f for f in verdict.findings if f.ruleId == "REG-SAFE-01")
    assert (safe.needsReview is True) == (severity == 2)
    assert verdict.safety is not None and verdict.safety.source == "guardian"


async def test_safety_unavailable_fails_closed():
    impl, store, _ = gate(FakeRead(words((HEADLINE, 0.06))), Safety(RuntimeError("down")))
    verdict = await impl.evaluate(ctx(), compose(store, [asset()]), brand())
    assert verdict.verdict == "fail"
    safe = next(f for f in verdict.findings if f.ruleId == "REG-SAFE-01")
    assert safe.evidence == "IMAGE_SAFETY_UNAVAILABLE"


async def test_composer_safety_is_used_and_worst_asset_wins():
    good = asset(1, safety={"worstSeverity": 0})
    bad = asset(2, safety={"worstSeverity": 4})
    impl, store, repo = gate(FakeRead(words((HEADLINE, 0.06))), Safety(RuntimeError("unused")))
    verdict = await impl.evaluate(ctx(), compose(store, [good, bad]), brand())
    assert verdict.verdict == "fail"
    assert len(repo.docs) == 2


async def test_second_attempt_does_not_recompose_again():
    impl, store, repo = gate(FakeRead(words((HEADLINE, 0.06), ("QWXZ PLOK", 0.6))))
    composed = compose(store, [asset()])
    await impl.evaluate(ctx(), composed, brand())
    await impl.evaluate(ctx(), composed, brand())
    docs = sorted(repo.docs.values(), key=lambda d: d["attempt"])
    assert [d["attempt"] for d in docs] == [1, 2]
    assert docs[1]["route"] == "finish"


async def test_invalid_asset_never_lets_the_final_gate_pass():
    impl, store, _ = gate(FakeRead(words((HEADLINE, 0.06))))
    good = asset(1)
    composed = compose(store, [good])
    composed.assets.append({"schemaVersion": 1, "composedAssetId": "bad"})
    verdict = await impl.evaluate(ctx(), composed, brand())
    assert verdict.verdict != "pass"
    assert any(f.ruleId == "GRD-GATE-01" and f.needsReview for f in verdict.findings)


async def test_findings_of_every_asset_are_carried():
    impl, store, _ = gate(FakeRead(words((HEADLINE, 0.06), ("QWXZ PLOK", 0.6))))
    verdict = await impl.evaluate(ctx(), compose(store, [asset(1), asset(2)]), brand())
    assert any(f.fix == "post" for f in verdict.findings)
