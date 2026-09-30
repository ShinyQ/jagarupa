"""The 011 MCP `validate_channel_spec` port uses the 009 validation service (FR-045)."""

from __future__ import annotations

from app.campaign_library import channel_check
from tests.conftest import build_env


async def test_validation_service_registered_for_mcp():
    env = await build_env()
    try:
        assert channel_check.get() is env.services.channels.validation
    finally:
        await env.services.runs.shutdown()
