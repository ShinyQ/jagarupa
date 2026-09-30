"""T030 (SC-010): every registry adapter's capabilities validate against image-capabilities.v1
and match config; invalid capabilities fail; Kontext is enabled by configuration alone."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

from app.images.providers.registry import ProviderRegistry
from app.images.providers.safe import SafeProvider
from app.images.safety import ImageSafety
from tests.images.helpers import catalog

REPO = Path(__file__).resolve().parents[4]
SCHEMA = json.loads((REPO / "contracts/images/image-capabilities.v1.schema.json").read_text())
ENGINES = yaml.safe_load((REPO / "services/api/config/image_engines.yaml").read_text())["engines"]


def _registry(**overrides) -> ProviderRegistry:
    return ProviderRegistry(catalog(**overrides), ImageSafety(None, []))


def test_every_adapter_capabilities_validate_and_match_config():
    validator = Draft202012Validator(SCHEMA)
    by_id = {e["id"]: e for e in ENGINES}
    for provider in _registry().all():
        caps = provider.capabilities().model_dump(by_alias=True)
        assert not list(validator.iter_errors(caps)), provider.engine_id
        cfg = by_id[provider.engine_id]
        for key, value in cfg["capabilities"].items():
            assert caps[key] == value, (provider.engine_id, key)
        assert caps["builtinContentFilter"] == cfg["builtinFilter"]["status"]


def test_invalid_capability_fails(tmp_path):
    raw = yaml.safe_load((REPO / "services/api/config/image_engines.yaml").read_text())
    raw["engines"][0]["capabilities"]["sizeMode"] = "whatever"
    path = tmp_path / "engines.yaml"
    path.write_text(yaml.safe_dump(raw))
    with pytest.raises(ValueError):
        catalog(image_engines_path=path)


def test_kontext_enabled_by_configuration_only():
    reg = _registry(
        image_models_enabled="gpt-image-2,FLUX.1-Kontext-pro",
        image_models_allowed_umkm="gpt-image-2,flux-1-kontext-pro",
        image_deployments='{"FLUX.1-Kontext-pro":"image-kontext"}',
        image_endpoints='{"FLUX.1-Kontext-pro":"https://ai-jr-eus2-x.cognitiveservices.azure.com"}',
    )
    provider = reg.get("flux-1-kontext-pro")
    assert isinstance(provider, SafeProvider) and provider.safety_required
    assert provider.capabilities().deployment == "image-kontext"
    assert reg.catalog.selectable("flux-1-kontext-pro")


def test_unknown_engine_in_settings_fails_fast():
    with pytest.raises(ValueError):
        catalog(image_models_enabled="gpt-image-2,dall-e-9")
