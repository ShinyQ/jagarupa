"""validate_channel_spec contract (T051): frozen request and response schemas, their examples,
service output conformance and the MCP tool schema staying a projection of the response."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from app.channels.catalog import catalog
from app.channels.provider import ChannelPackProviderImpl
from app.channels.validation import ChannelValidationService
from app.core.errors import JrError
from tests.channels.doubles import encode, noise, plain

CONTRACTS = Path(__file__).resolve().parents[4] / "contracts"
CHANNELS = CONTRACTS / "channels"


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


REQUEST = _load(CHANNELS / "validate-channel-spec.request.v1.schema.json")
RESPONSE = _load(CHANNELS / "validate-channel-spec.response.v1.schema.json")
MCP = _load(CONTRACTS / "mcp/validate_channel_spec.json")


class _Ctx:
    tenant_id = "t-umkm-alpha"


def _service() -> ChannelValidationService:
    cat = catalog()
    return ChannelValidationService(cat, ChannelPackProviderImpl(cat))


def test_examples_validate():
    Draft202012Validator.check_schema(REQUEST)
    Draft202012Validator.check_schema(RESPONSE)
    Draft202012Validator(REQUEST).validate(
        _load(CHANNELS / "examples/validate-channel-spec.request.json")
    )
    Draft202012Validator(RESPONSE).validate(
        _load(CHANNELS / "examples/validate-channel-spec.response.json")
    )


@pytest.mark.parametrize(
    ("channel", "image", "fmt"),
    [
        ("tokopedia_main", plain(), "jpg"),
        ("ig_feed_4x5", noise((1080, 1350)), "jpg"),
        ("shopee_gallery", plain(color=(240, 240, 238)), "png"),
    ],
)
async def test_service_output_matches_the_response_schema(channel, image, fmt):
    data = encode(image, fmt)
    body = await _service().validate(
        _Ctx(), {"channelId": channel, "imageBase64": base64.b64encode(data).decode()}
    )
    Draft202012Validator(RESPONSE).validate(body)
    assert body["image"]["bytes"] == len(data) and body["image"]["format"] == fmt
    advice = None if body["packVerified"] else "channels.advice.label"
    assert body.get("adviceLabelKey") == advice
    by_id = {r["ruleId"]: r for r in body["results"]}
    # Raw bytes: lineage checks are never a pass, vision parts are delegated.
    assert by_id["CH-018"]["status"] == "not_evaluated"
    assert body["counts"]["notEvaluated"] == sum(
        r["status"] in ("not_evaluated", "delegated") for r in body["results"]
    )


async def test_checks_filter_and_summary():
    service = _service()
    data = base64.b64encode(encode(plain())).decode()
    body = await service.validate(
        _Ctx(), {"channelId": "tokopedia_main", "imageBase64": data, "checks": ["CH-001"]}
    )
    assert [r["ruleId"] for r in body["results"]] == ["CH-001"]
    assert body["summary"] == "pass"
    body = await service.validate(
        _Ctx(),
        {
            "channelId": "shopee_main",
            "imageBase64": base64.b64encode(encode(plain((1000, 1000)))).decode(),
            "checks": ["CH-001"],
        },
    )
    assert body["summary"] == "fail_blocker" and body["counts"]["blocker"] == 1


async def test_refusals():
    service = _service()
    with pytest.raises(JrError) as unknown:
        await service.validate(_Ctx(), {"channelId": "myspace_main", "imageBase64": "AAAA"})
    assert unknown.value.code == "CHANNEL_UNKNOWN"
    too_big = "A" * (8 * 1024 * 1024 * 4 // 3 + 64)
    with pytest.raises(JrError) as big:
        await service.validate(_Ctx(), {"channelId": "ig_feed_4x5", "imageBase64": too_big})
    assert big.value.code == "IMAGE_TOO_LARGE"
    with pytest.raises(JrError) as ref:
        await service.validate(_Ctx(), {"channelId": "ig_feed_4x5", "imageRef": "../x.jpg"})
    assert ref.value.code == "NOT_FOUND"


def test_mcp_tool_is_a_projection_of_the_response():
    out = MCP["outputSchema"]
    assert set(out["properties"]) <= set(RESPONSE["properties"])
    assert set(out["required"]) <= set(RESPONSE["required"])
    result_props = set(RESPONSE["$defs"]["result"]["properties"])
    mcp_result = out["properties"]["results"]["items"]["properties"]
    # `message` is the only field 011 renders itself (in the requested language).
    assert set(mcp_result) - {"message"} <= result_props
    assert set(MCP["inputSchema"]["properties"]) <= set(REQUEST["properties"])
