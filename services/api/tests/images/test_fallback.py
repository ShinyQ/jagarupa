"""T050: eligibility rules and the 180 s bound (injected clock)."""

from __future__ import annotations

import pytest

from app.images.capabilities import ImageOp, ImageReference, RenderTarget
from app.images.fallback import eligible, next_engine
from app.images.service import RenderRun
from app.runs.kinds.base import RunFailed
from tests.conftest import TENANT_A, build_env
from tests.images.helpers import catalog

OP = ImageOp(
    stage="draft",
    operation="generate",
    prompt="p",
    target=RenderTarget(ratio="1:1", width=1080, height=1080),
)


def test_eligibility_rules():
    cat = catalog()
    allowed = ["gpt-image-2", "gpt-image-2.5-flare", "flux-2-pro"]
    assert next_engine(cat, "gpt-image-2", allowed, OP, lambda e: True) == "gpt-image-2.5-flare"
    assert (
        next_engine(cat, "gpt-image-2", ["gpt-image-2", "flux-2-pro"], OP, lambda e: True)
        == "flux-2-pro"
    )
    assert next_engine(cat, "gpt-image-2", allowed, OP, lambda e: e == "flux-2-pro") == "flux-2-pro"
    assert next_engine(cat, "flux-2-pro", allowed, OP, lambda e: True) is None  # MAI preview-gated
    masked = ImageOp(
        stage="refine",
        operation="edit",
        prompt="p",
        target=OP.target,
        references=[ImageReference("product_cutout", b"x")],
        mask=b"m",
    )
    assert (
        next_engine(cat, "gpt-image-2", ["gpt-image-2", "flux-2-pro"], masked, lambda e: True)
        is None
    )
    assert not eligible(False, True) and not eligible(True, False) and eligible(True, True)


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        self.now += 20.0
        return self.now


async def _stuck_run(allow: bool, allowed: list[str] | None = None):
    env = await build_env()
    images = env.services.images
    images.clock = Clock()
    images.gates.clock = images.clock
    gate = images.gates.get("gpt-image-2", 5, 2)
    gate.clock = images.clock
    gate.in_flight = gate.concurrency  # engine saturated for the whole test
    events = []

    async def emit(t, d):
        events.append((t, d))

    run = RenderRun(
        run_id="r-0123456789AB",
        emit=emit,
        cancelled=lambda: False,
        image={"servedEngine": "gpt-image-2", "allowFallback": allow, "switches": []},
        reserved_image_credits=1,
    )
    ctx = env.ctx(TENANT_A)
    return images, run, ctx, events, env


async def test_waits_then_quota_exhausted_without_consent():
    images, run, ctx, events, env = await _stuck_run(False)
    with pytest.raises(RunFailed) as failed:
        await images.render(ctx, run, OP)
    assert failed.value.code == "IMAGE_QUOTA_EXHAUSTED"
    assert any(t == "status.waiting_quota" and d["resource"] == "gpt-image-2" for t, d in events)
    await env.services.runs.shutdown()


async def test_budget_exhausted_switches_with_consent():
    images, run, ctx, events, env = await _stuck_run(True)
    result = await images.render(ctx, run, OP)
    assert result.engine_id == "gpt-image-2.5-flare"
    switched = [d for t, d in events if t == "image.engine_switched"]
    assert switched and switched[0]["reason"] == "throttled"
    await env.services.runs.shutdown()
