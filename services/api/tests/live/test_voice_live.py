"""T056 (015 SC-004, SC-008): voice brief against `dev`. Manual dispatch only: needs `az login`,
services/api/.env from azd, JR_LIVE_TESTS=1 and tests/golden_voice/demo-sentence.webm. Calls
Speech, G1 and the Brief agent once; starts no run. Asserts the demo claim is flagged, the draft
carries a TTL and no audio is stored in the draft."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

import pytest

from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID, get_settings
from app.services import Services
from app.tenancy.context import TenantContext

pytestmark = pytest.mark.live

CLIP = Path(__file__).resolve().parents[1] / "golden_voice" / "demo-sentence.webm"


async def test_demo_sentence_is_flagged_and_mapped():
    if not CLIP.exists():
        pytest.skip("golden clip demo-sentence.webm not recorded yet")
    services = Services.from_cosmos(get_settings())
    voice = services.voice
    assert voice is not None and voice.enabled, "voice brief not configured on dev"
    try:
        tenant = await services.tenants.system_get_tenant(DEMO_TENANT_ID)
        membership = await services.tenants.system_get_membership(DEMO_TENANT_ID, DEMO_USER_ID)
        ctx = TenantContext.for_member(tenant, DEMO_USER_ID, list(membership.roles), True, "live")
        await voice.consent.accept(ctx, voice.config.consent_version, "id")
        created = await voice.create(
            ctx,
            CLIP.read_bytes(),
            "audio/webm",
            locale="id-ID",
            client_request_id=str(uuid.uuid4()),
            sample=True,
        )
        view = created.view
        assert any(
            "langsing" in f["evidence"]["quote"].lower() for f in view["screening"]["findings"]
        )
        mapped = await voice.map(ctx, view["voiceBriefId"], {})
        assert any("langsing" in c for c in mapped["mapping"]["proposedBrief"].get("claims", []))
        stored = await voice.repo.get(ctx, view["voiceBriefId"])
        assert stored is not None and "ttl" in stored and 0 < stored["ttl"] <= 86400
        assert "webm" not in json.dumps(stored.get("transcript")) and "data" not in stored["audio"]
        await voice.discard(ctx, view["voiceBriefId"])
    finally:
        await services.close()
