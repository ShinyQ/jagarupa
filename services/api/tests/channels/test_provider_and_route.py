"""Channel pack provider (T047) and the validate route (T049): composed asset documents through
the tenant's composer storage, 008/007 mappings, the rules hook slot, tenant isolation and the
demo policy."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import pytest

from app.campaign.hooks.channel_provider import (
    get_channel_pack_provider,
    set_channel_pack_provider,
)
from app.campaign.hooks.rules import DefaultRules
from app.campaign.models import Finding
from app.channels.catalog import catalog
from app.channels.provider import ChannelPackProviderImpl, to_finding, to_rule_result
from app.composer.repository import ComposerRepository
from tests.campaign.doubles import MemCampaignRepository
from tests.channels.doubles import RESULT_VALIDATOR, MemComposerStorage, encode, plain
from tests.conftest import TENANT_A, TENANT_B, build_env, demo_client

RUN = "r-01JR8Z000000000000"
ASSET = "ca-01JR8Z1Q2W3E4R5T6Y"
REF = f"runs/{RUN}/composed/tokopedia_main.jpg"
SPECS = Path(__file__).resolve().parents[4] / "specs"


def composed_doc(**extra) -> dict:
    return {
        "schemaVersion": 1,
        "id": ASSET,
        "composedAssetId": ASSET,
        "runId": RUN,
        "candidateId": None,
        "channelId": "tokopedia_main",
        "generationMode": "cutout_on_white",
        "status": "composed",
        "file": {
            "ref": REF,
            "width": 1200,
            "height": 1200,
            "bytes": 1,
            "format": "jpg",
            "contentHash": "0" * 64,
        },
        "layout": [{"role": "product", "box": [0.3, 0.3, 0.4, 0.4]}],
        "lineage": {"rawGenerationIds": [], "c2paPresent": False, "libraryAssetIds": []},
        "metadata": {"digitalSourceType": "none", "xmpWritten": False, "forbiddenFound": []},
        **extra,
    }


@pytest.fixture
async def chan_env():
    storage, repo = MemComposerStorage(), MemCampaignRepository()
    env = await build_env(campaign_repo=repo, composer_storage=storage)
    for tenant in (TENANT_A, TENANT_B):
        ctx = env.ctx(tenant)
        await storage.put(ctx, REF, encode(plain()), ai=False)
    await ComposerRepository(repo).put_asset(env.ctx(TENANT_A), composed_doc())
    yield env
    await env.services.runs.shutdown()
    set_channel_pack_provider(None)


async def test_provider_checks_a_composed_asset(chan_env):
    provider = chan_env.services.channels.provider
    assert get_channel_pack_provider() is provider
    results = await provider.channel_checks(chan_env.ctx(TENANT_A), composed_doc(), None, ocr=[])
    for body in results:
        RESULT_VALIDATOR.validate(body)
    by_id = {r["ruleId"]: r for r in results}
    assert by_id["CH-001"]["status"] == "pass"
    assert by_id["CH-007"]["status"] == "pass"  # the stored file is pure white
    assert by_id["CH-008"]["status"] == "fail"  # 40% long-side fill on a 70..90% pack
    assert by_id["CH-018"]["status"] == "not_applicable"  # Mode A, no generated pixels
    assert by_id["CH-019"]["status"] == "not_applicable"
    rule = to_rule_result(by_id["CH-005"])
    assert rule == {"ruleId": "CH-005", "status": "delegated", "owner": "009"}
    finding = to_finding(by_id["CH-008"])
    Finding.model_validate(finding)
    assert finding["fix"] == "post" and finding["targetAgent"] == "composer"
    assert to_finding(by_id["CH-001"]) is None


def test_rule_result_matches_the_008_schema():
    from jsonschema import Draft202012Validator

    schema = json.loads(
        (SPECS / "008-rules-packs-compliance/contracts/copy-rules.v1.schema.json").read_text()
    )
    validator = Draft202012Validator({"$defs": schema["$defs"], "$ref": "#/$defs/ruleResult"})
    for body in (
        {"ruleId": "CH-010", "status": "not_evaluated", "reason": "ocr_unavailable"},
        {"ruleId": "CH-011", "status": "fail", "fix": "input", "targetAgent": "user"},
    ):
        validator.validate(to_rule_result(body))
    finding = to_finding(
        {
            "ruleId": "CH-011",
            "status": "fail",
            "severity": "BLOCKER",
            "fix": "input",
            "targetAgent": "user",
            "messageKey": "channels.check.ch011.seller",
            "verified": False,
        }
    )
    assert finding["fix"] == "none" and finding["targetAgent"] == "none"


async def test_default_rules_hook_delegates_to_the_slot(chan_env):
    set_channel_pack_provider(None)
    rules = DefaultRules()
    assert await rules.channel_checks(chan_env.ctx(TENANT_A), composed_doc(), None) == []
    set_channel_pack_provider(ChannelPackProviderImpl(catalog()))
    results = await rules.channel_checks(chan_env.ctx(TENANT_A), composed_doc(), None)
    assert {r["ruleId"] for r in results} >= {"CH-001", "CH-027"}


async def test_validate_route_with_base64(chan_env):
    body = {"channelId": "ig_feed_4x5", "imageBase64": base64.b64encode(encode(plain())).decode()}
    async with chan_env.client_for(TENANT_A) as client:
        res = await client.post("/api/v1/channel-packs/validate", json=body)
        view = await client.get("/api/v1/channel-packs", params={"lang": "en"})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["summary"] == "fail_blocker"  # 1200x1200 on a 1080x1350 pack (CH-001)
    assert data["image"] == {
        "width": 1200,
        "height": 1200,
        "bytes": len(encode(plain())),
        "format": "jpg",
    }
    assert view.status_code == 200
    assert {c["channelId"] for c in view.json()["channels"]} == set(catalog().packs)


async def test_validate_route_resolves_only_the_caller_tenant(chan_env):
    async with chan_env.client_for(TENANT_A) as client:
        own = await client.post(
            "/api/v1/channel-packs/validate",
            json={"channelId": "tokopedia_main", "composedAssetId": ASSET},
        )
        by_ref = await client.post(
            "/api/v1/channel-packs/validate", json={"channelId": "tokopedia_main", "imageRef": REF}
        )
        bad_ref = await client.post(
            "/api/v1/channel-packs/validate",
            json={"channelId": "tokopedia_main", "imageRef": f"{TENANT_B}/{REF}"},
        )
        unknown = await client.post(
            "/api/v1/channel-packs/validate", json={"channelId": "myspace_main", "imageRef": REF}
        )
    assert own.status_code == 200, own.text
    assert {r["ruleId"]: r for r in own.json()["results"]}["CH-008"]["status"] == "fail"
    assert by_ref.status_code == 200
    assert bad_ref.status_code == 404
    assert unknown.status_code == 422 and unknown.json()["error"]["code"] == "CHANNEL_UNKNOWN"
    async with chan_env.client_for(TENANT_B, "u-bravo") as client:
        other = await client.post(
            "/api/v1/channel-packs/validate",
            json={"channelId": "tokopedia_main", "composedAssetId": ASSET},
        )
    assert other.status_code == 404


async def test_validate_route_refuses_bad_bytes_and_demo(chan_env):
    png_gif = base64.b64encode(b"GIF89a" + b"\x00" * 64).decode()
    async with chan_env.client_for(TENANT_A) as client:
        gif = await client.post(
            "/api/v1/channel-packs/validate",
            json={"channelId": "ig_feed_4x5", "imageBase64": png_gif},
        )
        garbage = await client.post(
            "/api/v1/channel-packs/validate",
            json={"channelId": "ig_feed_4x5", "imageBase64": "not base64!"},
        )
    assert gif.status_code == 422 and gif.json()["error"]["code"] == "IMAGE_UNREADABLE"
    assert garbage.status_code == 422 and garbage.json()["error"]["code"] == "IMAGE_UNREADABLE"
    async with demo_client(chan_env) as client:
        demo = await client.post(
            "/api/v1/channel-packs/validate", json={"channelId": "ig_feed_4x5", "imageRef": REF}
        )
    assert demo.status_code == 403 and demo.json()["error"]["code"] == "DEMO_READ_ONLY"
