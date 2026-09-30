"""T054 (FR-011 to FR-013): imageAutoFallback, owner-only, parity-aware refusals, audit,
effective default and notice."""

from __future__ import annotations

from app.images.catalog import ParityEngine
from app.tenancy.models import TenantSettings
from tests.conftest import TENANT_A, build_env, make_settings


async def test_auto_fallback_defaults_on_and_is_audited(env):
    async with env.client_for() as client:
        tenant = (await client.get("/api/v1/tenant")).json()
        assert tenant["settings"]["imageAutoFallback"] is True
        res = await client.patch(
            "/api/v1/tenant/settings",
            json={"imageAutoFallback": False, "imageEngineDefault": "flux-2-pro"},
        )
        assert res.status_code == 200, res.text
        assert res.json()["settings"]["imageAutoFallback"] is False
        catalog = (await client.get("/api/v1/image-engines")).json()
        assert catalog["autoFallback"] is False and catalog["effectiveDefault"] == "flux-2-pro"
    audit = [e for e in env.audit.entries if e["action"] == "settings.updated"]
    assert audit[-1]["after"]["imageAutoFallback"] is False
    assert audit[-1]["before"]["imageAutoFallback"] is True


async def test_parity_hidden_engine_refused_and_hidden(env):
    env.services.catalog.parity.engines["flux-2-pro"] = ParityEngine(
        status="below_bar", hidden=True
    )
    async with env.client_for() as client:
        res = await client.patch(
            "/api/v1/tenant/settings", json={"imageEnginesAllowed": ["gpt-image-2", "flux-2-pro"]}
        )
        assert res.json()["error"]["details"]["reason"] == "parity_hidden"
        ids = [e["id"] for e in (await client.get("/api/v1/image-engines")).json()["items"]]
        assert "flux-2-pro" not in ids


async def test_stale_default_uses_platform_default_with_notice():
    env = await build_env(make_settings())
    doc = env.tenants.tenants[TENANT_A]
    doc["settings"]["imageEngineDefault"] = "FLUX.2-pro"  # 001 stored alias
    doc["settings"]["imageEnginesAllowed"] = ["gpt-image-2", "FLUX.2-pro", "dall-e-9"]
    async with env.client_for() as client:
        body = (await client.get("/api/v1/image-engines")).json()
        assert body["effectiveDefault"] == "flux-2-pro"
        assert body["settingsNotice"] == "engine_allowed_unavailable"
        res = await client.patch("/api/v1/tenant/settings", json={"locale": "en"})
        assert res.status_code == 200  # stale values never block an unrelated change
    await env.services.runs.shutdown()


def test_effective_default_falls_back_to_platform_default():
    from tests.images.helpers import catalog

    cat = catalog(image_models_enabled="gpt-image-2,gpt-image-2.5-flare")
    stored = TenantSettings(
        image_engine_default="flux-2-pro", image_engines_allowed=["gpt-image-2", "flux-2-pro"]
    )
    assert cat.effective_default(stored) == "gpt-image-2"
    assert cat.settings_notice(stored) == "engine_default_unavailable"
