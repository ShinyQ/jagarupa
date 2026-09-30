"""T054 (FR-053): tenant A can never read, map, confirm, discard or admit tenant B's voice brief,
and mapping input for tenant A never contains tenant B's products."""

from __future__ import annotations

import json

from tests.conftest import TENANT_A, TENANT_B
from tests.voice.conftest import accept_consent, build_voice_env, upload


async def test_voice_brief_is_invisible_across_tenants():
    venv = await build_voice_env()
    seen_payloads: list[str] = []
    original = venv.agents.responders["voice_mapping"]

    def spy(system, content, output):
        seen_payloads.append(json.dumps(content))
        return original(system, content, output)

    venv.agents.responders["voice_mapping"] = spy
    try:
        async with venv.client(TENANT_B) as b:
            await accept_consent(b)
            vb_b = (await upload(b)).json()["voiceBriefId"]
        async with venv.client(TENANT_A) as a:
            await accept_consent(a)
            vb_a = (await upload(a)).json()["voiceBriefId"]
            base = f"/api/v1/voice-briefs/{vb_b}"
            codes = [
                (await a.get(base)).status_code,
                (await a.delete(base)).status_code,
                (await a.post(f"{base}/transcript", json={"text": "halo"})).status_code,
                (await a.post(f"{base}/mapping", json={"touchedFields": []})).status_code,
                (
                    await a.post(
                        f"{base}/confirmations",
                        json={"items": [{"field": "product", "action": "confirmed"}]},
                    )
                ).status_code,
            ]
            brief = venv.cenv.brief(TENANT_A, voiceBriefId=vb_b)
            admit = await a.post("/api/v1/runs", json={"kind": "campaign", "input": brief})
            current = (await a.get("/api/v1/voice-briefs/current")).json()
            mapped = await a.post(
                f"/api/v1/voice-briefs/{vb_a}/mapping", json={"touchedFields": []}
            )
        assert codes == [404] * 5
        assert admit.status_code == 404 and admit.json()["error"]["code"] == "NOT_FOUND"
        assert current["voiceBriefId"] == vb_a
        assert mapped.status_code == 200
        assert venv.repo.drafts[(TENANT_B, vb_b)]["status"] == "screened"
        payload = seen_payloads[-1]
        assert venv.sku(TENANT_A) in payload and venv.sku(TENANT_B) not in payload
        consent_tenants = {t for t, _ in venv.repo.consents}
        assert consent_tenants == {TENANT_A, TENANT_B}
    finally:
        await venv.env.services.runs.shutdown()
