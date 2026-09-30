"""T011: size planning table over doc 09 section 7 ratios."""

from __future__ import annotations

import pytest
from PIL import Image

from app.images import sizing
from app.images.capabilities import Size
from tests.images.helpers import catalog

CAT = catalog(image_models_allowed_umkm="*")


def _plan(engine, w, h, gen=None):
    caps = CAT.capabilities(engine)
    return sizing.plan(
        caps, Size(width=w, height=h), Size(width=gen[0], height=gen[1]) if gen else None
    )


@pytest.mark.parametrize(
    ("target", "gen", "request_size", "method"),
    [
        ((1080, 1080), None, (1088, 1088), "crop"),
        ((1080, 1350), None, (1088, 1360), "crop"),
        ((1080, 1920), None, (1088, 1920), "crop"),
        ((1200, 628), (1216, 640), (1216, 640), "crop_scale"),
        ((1500, 1500), None, (1504, 1504), "crop"),
        ((1440, 1800), None, (1440, 1808), "crop"),
        ((2000, 1000), None, (2000, 1008), "crop"),
        ((1200, 1200), None, (1200, 1200), "none"),
    ],
)
def test_gpt_image_2_multiple_of_16(target, gen, request_size, method):
    plan = _plan("gpt-image-2", *target, gen=gen)
    assert (plan.request.width, plan.request.height) == request_size
    assert plan.method == method and not plan.soft


def test_flux_multiple_of_16_uses_gen_request_and_budget():
    assert _plan("flux-2-pro", 1080, 1920).request.label() == "1088x1920"
    assert _plan("flux-2-pro", 1500, 1500).request.label() == "1504x1504"


def test_mai_pixel_budget_native_and_scaled():
    assert _plan("mai-image-2.6-flash", 1080, 1920).request.label() == "1080x1920"
    assert _plan("mai-image-2.6-flash", 1080, 1080).method == "none"
    small = _plan("mai-image-2.6-flash", 1200, 628)
    assert min(small.request.width, small.request.height) >= 768
    big = _plan("mai-image-2.6-flash", 1440, 1800)
    assert big.request.pixels <= 2_359_296 and big.upscale_pct > 0


def test_mini_fixed_sizes_flag_soft_upscale():
    square = _plan("gpt-image-1-mini", 1080, 1080)
    assert square.request.label() == "1024x1024" and not square.soft
    story = _plan("gpt-image-1-mini", 1080, 1920)
    assert story.request.label() == "1024x1536" and story.soft


@pytest.mark.parametrize(
    ("delivered", "target"),
    [((1088, 1088), (1080, 1080)), ((1216, 640), (1200, 628)), ((1024, 1536), (1080, 1920))],
)
def test_fit_returns_exact_target(delivered, target):
    image = Image.new("RGB", delivered)
    fp = sizing.fit_plan(
        Size(width=delivered[0], height=delivered[1]), Size(width=target[0], height=target[1])
    )
    assert sizing.fit(image, fp).size == target
