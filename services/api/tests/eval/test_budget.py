"""016 T025: image, USD and wall clock caps stop further briefs and the run ends partial."""

from __future__ import annotations

from app.eval.budget import BriefPlan, BudgetGuard, planned_images
from app.eval.config import Budget


def _guard(images=180, usd=10.0, seconds=10800) -> BudgetGuard:
    return BudgetGuard(Budget(maxImageCalls=images, maxUsd=usd, maxDurationS=seconds))


def test_planned_images_from_profile():
    assert planned_images(["ig_feed_4x5", "wa_status_9x16"], True, 4, 2, 1) == 14
    assert planned_images(["gofood_menu"], False, 4, 2, 1) == 0


def test_image_cap_stops_next_brief():
    guard = _guard(images=30)
    assert guard.allows(BriefPlan(14, 0.7), 0)
    guard.consume(14, 0.7)
    assert guard.allows(BriefPlan(14, 0.7), 60)
    guard.consume(10, 0.5)
    assert not guard.allows(BriefPlan(14, 0.7), 120)
    assert guard.exceeded == "image_calls"
    assert guard.consumed() == {"imageCalls": 24, "usd": 1.2, "durationS": 120}


def test_usd_and_duration_caps_and_refusals_are_free():
    guard = _guard(usd=1.0)
    guard.consume(5, 0.9)
    assert guard.allows(BriefPlan(0, 0.0), 10)  # a must-refuse brief plans no image call
    assert not guard.allows(BriefPlan(3, 0.2), 10) and guard.exceeded == "usd"
    timed = _guard(seconds=600)
    assert not timed.allows(BriefPlan(0, 0.0), 600) and timed.exceeded == "duration"
