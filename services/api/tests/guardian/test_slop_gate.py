"""T041 (US2): Slop gate bands, post-only routing, anatomy BLOCKER on people and the sameness
hint, run through the real engine on synthetic images with in-process doubles (no Azure)."""

from __future__ import annotations

import asyncio
import io

import numpy as np
import pytest
from PIL import Image

from app.campaign import hooks
from app.campaign.hooks.base import BrandContext
from app.campaign.hooks.rules import DefaultRules
from app.core.config import Settings
from app.guardian import engine as engine_mod
from app.guardian.aggregate import Evidence, aggregate
from app.guardian.calibration import load_calibration
from app.guardian.definition import (
    FileSlopDefinitionProvider,
    load_definition,
    load_gates,
    load_messages,
)
from app.guardian.engine import GuardianDeps, GuardianEngine, Subject
from app.guardian.vision.judge import VisionJudges
from app.tenancy.context import TenantContext
from app.tenancy.models import Tenant
from tests.guardian.doubles import FakeEmbed, FakeJudgeChat, FakeRead, MemGuardianRepository
from tests.guardian.doubles import judgment as make_judgment
from tests.guardian.test_aggregate import ALL_GOOD, RUBRIC, evidence

RUN = "r-01JAGARUPARUN00007A"
CAND = "cand-01JAGARUPACAND00007"


def ctx() -> TenantContext:
    tenant = Tenant(tenant_id="t-umkm-alpha", display_name="alpha", settings={})
    return TenantContext.for_member(tenant, "u-alpha", ["owner"], False, "req")


def brand() -> BrandContext:
    return BrandContext(
        brand_id="b-alpha",
        kit_version=1,
        source="auto_brand_kit",
        register="santai_umkm",
        presets=[],
        rubric_id="rb-alpha",
        rubric_version="1.0.0",
        rubric=RUBRIC,
    )


def image(saturated: bool = False) -> bytes:
    rng = np.random.default_rng(7)
    base = rng.integers(90, 150, size=(320, 256, 3), dtype=np.uint8)
    if saturated:
        base[:, :] = (250, 20, 20)
    out = io.BytesIO()
    Image.fromarray(base).save(out, "PNG")
    return out.getvalue()


def make_engine(chat: FakeJudgeChat) -> tuple[GuardianEngine, MemGuardianRepository]:
    settings = Settings(_env_file=None)
    repo = MemGuardianRepository()
    deps = GuardianDeps(
        settings=settings,
        repo=repo,
        definitions=FileSlopDefinitionProvider(load_definition()),
        calibration=load_calibration(),
        gates=load_gates(),
        messages=load_messages(),
        read=FakeRead(),
        embed=FakeEmbed(),
        judges=VisionJudges(chat, settings),
        code_slots=asyncio.Semaphore(2),
    )
    return GuardianEngine(deps), repo


@pytest.fixture(autouse=True)
def _rules():
    hooks.set_default("rules", DefaultRules())
    yield
    hooks.reset()


def subject(data: bytes, **kw) -> Subject:
    return Subject(
        stage="in_loop",
        run_id=RUN,
        subject_id=CAND,
        candidate_id=CAND,
        loop=0,
        attempt=1,
        image=data,
        brand=brand(),
        **kw,
    )


@pytest.mark.parametrize(
    ("score", "band", "verdict"),
    [(4, "pass", "pass"), (3, "refine", "refine"), (1, "fail", "fail")],
)
def test_slop_bands(score, band, verdict):
    scores = {k: (score if k[0] == "slop" else 5) for k in ALL_GOOD}
    agg = aggregate(evidence(scores=scores), load_definition(), RUBRIC, load_gates())
    assert agg.slop is not None and agg.slop.band == band
    if band != "pass":
        assert agg.verdict == verdict


def test_slop_64_refine_55_fail():
    defn = load_definition()
    from app.guardian.aggregate import slop_band

    assert slop_band(64, defn) == "refine" and slop_band(55, defn) == "fail"
    assert slop_band(75, defn) == "pass" and slop_band(60, defn) == "refine"


async def test_post_only_saturation_routes_to_composer():
    chat = FakeJudgeChat({"chat": make_judgment(ALL_GOOD)})
    engine, _ = make_engine(chat)
    result = await engine.evaluate(ctx(), subject(image(saturated=True)))
    verdict = result.verdict
    slop_codes = [
        f for f in verdict.findings if f.method == "code" and f.ruleId.startswith("SLP-C0")
    ]
    assert any(f.ruleId == "SLP-C02" for f in slop_codes)
    assert all(f.fix == "post" and f.targetAgent == "composer" for f in slop_codes)
    assert not any(f.fix == "regenerate" for f in verdict.findings)
    assert result.route in ("copywriter_post", "copywriter")
    phases = [p.phase for p in verdict.phases or []]
    assert phases[:3] == ["code", "text", "vision_first"]


async def test_anatomy_blocker_fails_slop_g03_and_escalates(monkeypatch):
    monkeypatch.setattr(engine_mod, "detect_people", lambda cx: ([(0.3, 0.2, 0.2, 0.2)], []))
    anatomy = {
        "ruleId": "SLP-V02",
        "severity": "BLOCKER",
        "region": [0.3, 0.2, 0.2, 0.2],
        "fix": "regenerate",
        "shotSpecFields": ["people"],
    }
    chat = FakeJudgeChat(
        {
            "chat": make_judgment(ALL_GOOD, [anatomy]),
            "vision-judge": make_judgment(ALL_GOOD, [anatomy]),
        }
    )
    engine, _ = make_engine(chat)
    result = await engine.evaluate(ctx(), subject(image()))
    verdict = result.verdict
    gates = {g.gateId: g.result for g in verdict.hardGates or []}
    assert gates["SLP-G03"] == "fail"
    assert verdict.verdict == "fail" and verdict.score == 0
    assert verdict.borderline is True and verdict.judge == "final"
    assert [d for d, _ in chat.calls] == ["chat", "vision-judge"]
    v02 = next(f for f in verdict.findings if f.ruleId == "SLP-V02")
    assert v02.shotSpecFields == ["people"] and v02.targetAgent == "art_director"


async def test_unknown_and_code_rule_ids_from_the_judge_are_dropped():
    chat = FakeJudgeChat(
        {
            "chat": make_judgment(
                ALL_GOOD,
                [
                    {"ruleId": "BANK-01", "fix": "regenerate"},
                    {"ruleId": "SLP-C02", "fix": "post"},
                    {"ruleId": "SLP-V05", "fix": "post"},
                ],
            )
        }
    )
    engine, repo = make_engine(chat)
    result = await engine.evaluate(ctx(), subject(image()))
    ids = {f.ruleId for f in result.verdict.findings if f.method == "vision"}
    assert not ids & {"BANK-01", "SLP-V05"}
    warnings = next(iter(repo.docs.values()))["judgeWarnings"]
    assert {w["kind"] for w in warnings} >= {"unknown_rule", "disallowed_route"}


async def test_judge_failure_caps_at_refine():
    chat = FakeJudgeChat({"chat": RuntimeError("boom"), "chat-fallback": RuntimeError("boom")})
    engine, _ = make_engine(chat)
    result = await engine.evaluate(ctx(), subject(image()))
    assert result.verdict.verdict != "pass"
    assert any(f.ruleId == "GRD-JUDGE-01" for f in result.verdict.findings)
    assert result.verdict.judge == "code_only"


async def test_ocr_text_short_circuits_before_vision():
    from app.guardian.checks.base import OcrWord

    chat = FakeJudgeChat()
    engine, _ = make_engine(chat)
    engine.deps.read = FakeRead([OcrWord("PROMO", 0.95, (0.1, 0.1, 0.3, 0.05))])
    result = await engine.evaluate(ctx(), subject(image()))
    verdict = result.verdict
    assert verdict.verdict == "fail" and not chat.calls
    assert {p.phase: p.status for p in verdict.phases or []}["vision_first"] == "short_circuit"
    gates = {g.gateId: g.result for g in verdict.hardGates or []}
    assert gates["SLP-G01"] == "fail"
    finding = next(f for f in verdict.findings if f.ruleId == "SLP-C07")
    assert finding.fix == "regenerate" and finding.shotSpecFields


def test_sameness_is_a_minor_regenerate_hint():
    check = load_definition().check("SLP-C08")
    assert check is not None and check.severity == "MINOR" and check.fix == "regenerate"
    ev = Evidence(stage="in_loop", present=set())
    assert ev.loops_left
