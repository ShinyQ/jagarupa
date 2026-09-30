"""T015: pricing golden values (doc 22 sections 3.3, 3.4)."""

from __future__ import annotations

import pytest

from app.images.capabilities import RenderPlan, RenderTarget, Size
from app.images.catalog import ParityEngine
from app.images.pricing import PlannedOp
from tests.images.helpers import pricing


def _plan(w=1024, h=1024, **kw) -> RenderPlan:
    return RenderPlan(targets=[RenderTarget(ratio=f"{w}:{h}", width=w, height=h)], **kw)


def test_gpt_image_2_default_plan_near_doc_22():
    est = pricing().estimate("gpt-image-2", _plan())
    assert est.usd == pytest.approx(0.094, rel=0.10)
    assert est.approximate and est.price_table_version == "seed-2026-09-29"


def test_flux_story_about_six_cents():
    p = pricing()
    op = PlannedOp("final", "generate", "fixed", Size(width=1088, height=1920), 0)
    assert p.op_cost("flux-2-pro", op) == pytest.approx(0.06, abs=0.005)


def test_credits_use_iteration_cap_and_multiplier():
    p = pricing()
    # 2 low drafts (0.5 each) + 1 medium final + 2 medium refines (cap) = 4 credits.
    assert p.estimate("gpt-image-2", _plan()).credits == 4
    # FLUX: fixed quality 1 credit each x 5 ops x 1.5 = 7.5 -> 8.
    assert p.estimate("flux-2-pro", _plan()).credits == 8


def test_idr_rounded_up_to_rp10():
    p = pricing()
    assert p.idr(0.001) == 20  # 17.9 -> Rp20
    assert p.idr(0.1) == 1790


def test_one_generation_per_ratio():
    p = pricing()
    plan = RenderPlan(
        targets=[
            RenderTarget(ratio="1:1", width=1080, height=1080),
            RenderTarget(ratio="1:1", width=720, height=720),
        ]
    )
    single = RenderPlan(targets=[RenderTarget(ratio="1:1", width=1080, height=1080)])
    assert p.estimate("gpt-image-2", plan) == p.estimate("gpt-image-2", single)


def test_parity_override_clears_approximate():
    p = pricing()
    p.catalog.parity.engines["gpt-image-2"] = ParityEngine(
        status="measured", measured_prices={"low": 0.004, "medium": 0.04}
    )
    est = p.estimate("gpt-image-2", _plan())
    assert not est.approximate
