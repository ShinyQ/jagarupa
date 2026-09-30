"""FR-061: the api refuses to start with `max` effort, Sol above `high` or any gpt-6-astra."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.config import Settings


@pytest.mark.parametrize(
    "overrides",
    [
        {"chat_reasoning_effort": "max"},
        {"judge_reasoning_effort": "xhigh"},
        {"fallback_reasoning_effort": "max"},
        {"aoai_deployment_vision_judge": "gpt-6-astra"},
        {"image_deployments": '{"x": "gpt-6-astra-preview"}'},
    ],
)
def test_forbidden_model_settings_fail(overrides):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **overrides)


def test_astra_in_environment_fails(monkeypatch):
    monkeypatch.setenv("AOAI_DEPLOYMENT_JUDGE_PREMIUM", "gpt-6-astra")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_defaults_are_within_ceilings():
    settings = Settings(_env_file=None)
    assert settings.chat_reasoning_effort == "xhigh"
    assert settings.judge_reasoning_effort == "high"


def test_runtime_requires_azure_settings_unless_exporting():
    with pytest.raises(RuntimeError, match="no mock mode"):
        Settings(_env_file=None, JR_EXPORT_OPENAPI=False).require_runtime()
    Settings(_env_file=None, JR_EXPORT_OPENAPI=True).require_runtime()
