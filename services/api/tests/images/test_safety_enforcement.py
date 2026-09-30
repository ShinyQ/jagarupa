"""T031 (FR-043, FR-062): engines with builtinFilter `no`/`unverified` never yield an image
without a Content Safety decision; thresholds and fail-closed behavior."""

from __future__ import annotations

import pytest

from app.images.capabilities import Size
from app.images.providers.base import ProviderRequest
from app.images.providers.registry import ProviderRegistry
from app.images.providers.safe import SafeProvider
from app.images.safety import ImageSafety, SafetyDiscarded, SafetyUnavailable
from tests.doubles import FakeContentSafety, ScriptedAdapter
from tests.images.helpers import catalog

ADAPTERS = {k: ScriptedAdapter for k in ("aoai", "bfl", "mai")}


def _registry(cs) -> ProviderRegistry:
    cat = catalog(image_models_allowed_umkm="*", image_allow_preview_models=True)
    return ProviderRegistry(cat, ImageSafety(cs, ["jr-id-terms"]), adapters=ADAPTERS)


def _req() -> ProviderRequest:
    return ProviderRequest(prompt="scene", size=Size(width=1088, height=1088), quality=None)


async def _collect(provider):
    return [e async for e in provider.generate(_req())]


def test_every_provider_wrapped():
    reg = _registry(FakeContentSafety())
    required = {p.engine_id for p in reg.all() if p.safety_required}
    assert all(isinstance(p, SafeProvider) for p in reg.all())
    assert {"flux-2-pro", "flux-1-kontext-pro", "mai-image-2.6-flash"} <= required
    assert "gpt-image-2" not in required


@pytest.mark.parametrize("engine", ["flux-2-pro", "mai-image-2.6-flash"])
async def test_no_image_without_decision(engine):
    ScriptedAdapter.scripts = {}
    cs = FakeContentSafety(0)
    events = await _collect(_registry(cs).get(engine))
    assert events and all(e.safety and e.safety.source == "content_safety" for e in events)
    assert cs.text_calls == 1 and cs.image_calls == len(events)


async def test_severity_two_needs_review_and_four_discards():
    ScriptedAdapter.scripts = {}
    events = await _collect(_registry(FakeContentSafety(2)).get("flux-2-pro"))
    assert events[0].safety.action == "needs_review"
    with pytest.raises(SafetyDiscarded):
        await _collect(_registry(FakeContentSafety(4)).get("flux-2-pro"))


async def test_analysis_error_fails_closed_after_one_retry():
    ScriptedAdapter.scripts = {}
    cs = FakeContentSafety()
    cs.fail = True
    with pytest.raises(SafetyUnavailable):
        await _collect(_registry(cs).get("flux-2-pro"))
    assert cs.text_calls == 2


async def test_verified_engine_not_required():
    ScriptedAdapter.scripts = {}
    cs = FakeContentSafety()
    events = await _collect(_registry(cs).get("gpt-image-2"))
    assert events[0].safety.action == "not_required" and cs.image_calls == 0
