from __future__ import annotations

import pytest

from tests.health.env import health_env


@pytest.fixture
async def henv():
    env, sources = await health_env()
    yield env, sources
    await env.services.runs.shutdown()
