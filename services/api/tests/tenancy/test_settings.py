"""FR-024 to FR-026: settings validation, owner only, demo refused, audited, tenant scoped."""

from __future__ import annotations

import pytest

from tests.conftest import TENANT_A, TENANT_B, build_env, demo_client, make_settings


@pytest.mark.parametrize(
    ("patch", "reason"),
    [
        (
            {"imageEngineDefault": "flux-2-pro", "imageEnginesAllowed": ["gpt-image-2"]},
            "default_not_allowed",
        ),
        ({"imageEnginesAllowed": ["gpt-image-2", "dall-e-9"]}, "unknown_engine"),
        ({"imageEnginesAllowed": ["gpt-image-2", "gpt-image-1.5"]}, "not_offered"),
        ({"imageEnginesAllowed": ["gpt-image-2", "MAI-Image-2.6-Flash"]}, "preview_disabled"),
    ],
)
async def test_invalid_engine_settings_refused(env, patch, reason):
    async with env.client_for() as client:
        res = await client.patch("/api/v1/tenant/settings", json=patch)
        assert res.status_code == 422
        err = res.json()["error"]
        assert err["code"] == "ENGINE_NOT_ALLOWED" and err["details"]["reason"] == reason


async def test_valid_change_saved_and_audited(env):
    async with env.client_for() as client:
        res = await client.patch(
            "/api/v1/tenant/settings",
            json={"imageEngineDefault": "gpt-image-2.5-flare", "locale": "id"},
        )
        assert res.status_code == 200, res.text
        settings = res.json()["settings"]
        assert (
            settings["imageEngineDefault"] == "gpt-image-2.5-flare" and settings["locale"] == "id"
        )
        assert (await client.get("/api/v1/tenant")).json()["settings"]["locale"] == "id"
        engines = (await client.get("/api/v1/image-engines")).json()["items"]
        assert [e["id"] for e in engines if e["isDefault"]] == ["gpt-image-2.5-flare"]
        assert all(not e["preview"] for e in engines)
    audit = [e for e in env.audit.entries if e["action"] == "settings.updated"]
    assert len(audit) == 1 and audit[0]["tenantId"] == TENANT_A
    assert audit[0]["before"]["locale"] == "en" and audit[0]["after"]["locale"] == "id"
    assert env.tenants.tenants[TENANT_B]["settings"]["locale"] == "en"


async def test_preview_engine_allowed_when_enabled():
    env = await build_env(
        make_settings(image_allow_preview_models=True, image_models_allowed_umkm="*")
    )
    async with env.client_for() as client:
        res = await client.patch(
            "/api/v1/tenant/settings",
            json={"imageEnginesAllowed": ["gpt-image-2", "MAI-Image-2.6-Flash"]},
        )
        assert res.status_code == 200


async def test_demo_cannot_change_settings(env):
    async with demo_client(env) as demo:
        res = await demo.patch("/api/v1/tenant/settings", json={"locale": "id"})
        assert res.status_code == 403 and res.json()["error"]["code"] == "DEMO_READ_ONLY"
    assert env.tenants.tenants["t-umkm-busari"]["settings"]["locale"] == "en"


async def test_empty_patch_rejected(env):
    async with env.client_for() as client:
        assert (await client.patch("/api/v1/tenant/settings", json={})).status_code == 422


async def test_reseed_moves_demo_tenant_to_english_default(env):
    env.tenants.tenants["t-umkm-busari"]["settings"]["locale"] = "id"
    assert await env.services.tenancy.ensure_demo_tenant() is False
    assert env.tenants.tenants["t-umkm-busari"]["settings"]["locale"] == "en"
    audit = [e for e in env.audit.entries if e["action"] == "settings.updated"]
    assert audit[-1]["before"]["locale"] == "id" and audit[-1]["after"]["locale"] == "en"
    assert await env.services.tenancy.ensure_demo_tenant() is False
    assert len([e for e in env.audit.entries if e["action"] == "settings.updated"]) == len(audit)
