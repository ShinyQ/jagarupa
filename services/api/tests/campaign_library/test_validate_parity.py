"""T068 (FR-019): `validate_channel_spec` over the internal tool route returns exactly what the
009 service returns for the same input; an unknown channel is a 422 without internal details."""

from __future__ import annotations

import pytest

from app.campaign_library import channel_check
from app.core.errors import JrError
from tests.tenancy.cross_tenant_tools import build_tool_env

RESULT = {
    "channelId": "shopee_main",
    "catalogVersion": 3,
    "packVerified": True,
    "summary": "warnings",
    "results": [
        {"ruleId": "CH-001", "status": "pass", "severity": "BLOCKER", "messageKey": "ch.size"},
        {
            "ruleId": "CH-004",
            "status": "fail",
            "severity": "MINOR",
            "messageKey": "ch.text",
            "expected": "<= 20%",
            "actual": "24%",
            "message": "Teks terlalu banyak",
        },
    ],
}


class Service:
    async def validate(self, ctx, request):
        if request["channelId"] != "shopee_main":
            raise JrError("VALIDATION_ERROR", details={"fields": {"channelId": "unknown"}})
        return RESULT


@pytest.fixture
async def tools():
    built = await build_tool_env()
    channel_check.register(Service())
    yield built
    channel_check.register(None)
    await built.env.services.runs.shutdown()


async def test_tool_output_equals_service_output(tools):
    response = await tools.tool("validate_channel_spec", {"channelId": "shopee_main", "lang": "id"})
    assert response.status_code == 200
    assert response.json() == RESULT


async def test_unknown_channel_is_bad_args(tools):
    response = await tools.tool("validate_channel_spec", {"channelId": "nope_channel"})
    assert response.status_code == 422
    assert "Traceback" not in response.text


async def test_unregistered_service_is_unavailable(tools):
    channel_check.register(None)
    response = await tools.tool("validate_channel_spec", {"channelId": "shopee_main"})
    assert response.status_code == 503
