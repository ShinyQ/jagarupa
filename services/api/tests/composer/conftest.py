"""Composer fixtures: the 006 campaign env with the 009 Composer installed (composer storage
double with the official halal mark platform file)."""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest

from app.campaign import hooks
from tests.campaign.conftest import CampaignEnv, build_campaign_env
from tests.composer.doubles import MemComposerStorage, halal_png
from tests.doubles import ScriptedAdapter

HALAL_REF = "platform/marks/halal-bpjph.png"


@pytest.fixture(autouse=True)
def _reset_hooks():
    hooks.reset()
    ScriptedAdapter.scripts = {}
    ScriptedAdapter.calls = []
    yield
    hooks.reset()


@pytest.fixture
async def composer_env() -> AsyncIterator[CampaignEnv]:
    storage = MemComposerStorage({HALAL_REF: halal_png()})
    cenv = await build_campaign_env(composer_storage=storage)
    cenv.composer_storage = storage  # type: ignore[attr-defined]
    yield cenv
    await cenv.env.services.runs.shutdown()
