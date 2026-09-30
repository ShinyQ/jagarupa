from __future__ import annotations

import json

from jrhooks import engines

ENDPOINTS = {"aoai": "https://a/openai/v1/", "bfl": "https://a/", "mai": "https://b/"}


def test_default_flags():
    s = engines.compute({}, ENDPOINTS)
    assert s.enabled == ["gpt-image-2", "gpt-image-2.5-flare", "FLUX.2-pro"]
    assert s.fallback_order == ["gpt-image-2", "gpt-image-2.5-flare", "FLUX.2-pro"]
    assert s.allowed_umkm == ["gpt-image-2", "gpt-image-2.5-flare", "FLUX.2-pro"]
    assert s.deployments["FLUX.2-pro"] == "image-flux"
    assert s.endpoints["FLUX.2-pro"] == "https://a/"
    assert s.capacities["image-gpt2"] == 5


def test_only_gpt_image_2():
    s = engines.compute(
        {"JR_DEPLOY_IMAGE_FLARE": "false", "JR_DEPLOY_IMAGE_FLUX": "false", "JR_IMAGE_GPT2_CAPACITY": "8"}
    )
    assert s.enabled == ["gpt-image-2"]
    assert s.fallback_order == ["gpt-image-2"]
    assert s.allowed_umkm == ["gpt-image-2"]
    assert s.capacities == {"image-gpt2": 8}
    settings = s.as_app_settings()
    assert json.loads(settings["IMAGE_DEPLOYMENTS"]) == {"gpt-image-2": "image-gpt2"}
    assert json.loads(settings["IMAGE_RATE_LIMITS_RPM"]) == {"gpt-image-2": 5}


def test_mai_needs_preview_for_fallback():
    s = engines.compute({"JR_DEPLOY_IMAGE_MAI": "true"}, ENDPOINTS)
    assert "MAI-Image-2.6-Flash" in s.enabled
    assert s.endpoints["MAI-Image-2.6-Flash"] == "https://b/"
    assert "MAI-Image-2.6-Flash" not in s.fallback_order
    s2 = engines.compute({"JR_DEPLOY_IMAGE_MAI": "true", "JR_IMAGE_ALLOW_PREVIEW": "true"}, ENDPOINTS)
    assert s2.fallback_order[-1] == "MAI-Image-2.6-Flash"
    assert "MAI-Image-2.6-Flash" not in s2.allowed_umkm
