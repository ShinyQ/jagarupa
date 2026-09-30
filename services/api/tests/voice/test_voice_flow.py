"""US1, US2, US4, US7 through the api: consent gate, upload and transcript, live claim flag,
mapping with highlights, confirmations, admission with provenance, single use, limits, demo."""

from __future__ import annotations

import json
import uuid

from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID
from tests.conftest import TENANT_A
from tests.voice.conftest import DEMO_SENTENCE, accept_consent, tone, upload


async def _mapped(venv, client) -> dict:
    await accept_consent(client)
    res = await upload(client)
    assert res.status_code == 201, res.text
    vb = res.json()
    res = await client.post(f"/api/v1/voice-briefs/{vb['voiceBriefId']}/mapping",
                            json={"touchedFields": []})
    assert res.status_code == 200, res.text
    return res.json()


async def test_upload_requires_consent(voice_env):
    async with voice_env.client() as client:
        res = await upload(client)
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "VOICE_CONSENT_REQUIRED"
    assert voice_env.speech.calls == []


async def test_options_reflect_consent_and_limits(voice_env):
    async with voice_env.client() as client:
        before = (await client.get("/api/v1/voice/options")).json()
        await accept_consent(client)
        after = (await client.get("/api/v1/voice/options")).json()
    assert before["enabled"] and not before["consent"]["accepted"]
    assert after["consent"]["accepted"] and after["limits"]["dailyLimit"] == 30
    assert after["sampleAvailable"] is False and after["speechLocationLabel"] == "eastus2"
    actions = [e["action"] for e in voice_env.env.audit.entries]
    assert "voice.consent_granted" in actions


async def test_upload_transcribes_screens_and_stores_no_audio(voice_env):
    async with voice_env.client() as client:
        await accept_consent(client)
        res = await upload(client)
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["status"] == "screened" and body["transcript"]["text"] == DEMO_SENTENCE
    findings = body["screening"]["findings"]
    health = next(f for f in findings if f["ruleId"] == "CLM-HEALTH-01")
    assert health["severity"] == "BLOCKER" and health["field"] == "transcript"
    ev = health["evidence"]
    assert DEMO_SENTENCE[ev["start"] : ev["end"]] == "bikin langsing"
    assert body["screening"]["adviceLabel"] is True
    call = voice_env.speech.calls[0]
    assert call["locale"] == "id-ID" and "Sambal Bawang" in call["phrases"]
    stored = json.dumps(list(voice_env.repo.drafts.values()))
    assert "tenantId" not in body and "userId" not in json.dumps(body)
    assert "RIFF" not in stored and "audio/wav" in stored  # metadata only, never bytes


async def test_idempotent_upload_returns_first_result(voice_env):
    async with voice_env.client() as client:
        await accept_consent(client)
        first = await upload(client)
        second = await upload(client)
    assert first.status_code == 201 and second.status_code == 200
    assert first.json()["voiceBriefId"] == second.json()["voiceBriefId"]
    assert len(voice_env.speech.calls) == 1


async def test_newer_upload_discards_older_draft(voice_env):
    async with voice_env.client() as client:
        await accept_consent(client)
        first = (await upload(client)).json()
        second = (await upload(client, clientRequestId=str(uuid.uuid4()))).json()
        old = await client.get(f"/api/v1/voice-briefs/{first['voiceBriefId']}")
        current = await client.get("/api/v1/voice-briefs/current")
    assert old.status_code == 404
    assert current.json()["voiceBriefId"] == second["voiceBriefId"]


async def test_empty_transcript_is_no_speech_and_not_counted(voice_env):
    voice_env.speech.text = "  "
    async with voice_env.client() as client:
        await accept_consent(client)
        res = await upload(client)
        options = (await client.get("/api/v1/voice/options")).json()
    assert res.json()["error"]["code"] == "VOICE_NO_SPEECH"
    assert options["limits"]["dailyUsed"] == 0


async def test_speech_unavailable(voice_env):
    from app.core.errors import JrError

    voice_env.speech.error = JrError("SPEECH_UNAVAILABLE")
    async with voice_env.client() as client:
        await accept_consent(client)
        res = await upload(client)
    assert res.status_code == 503 and res.json()["error"]["code"] == "SPEECH_UNAVAILABLE"
    assert voice_env.repo.drafts == {}


async def test_mapping_fills_brief_and_highlights(voice_env):
    async with voice_env.client() as client:
        body = await _mapped(voice_env, client)
    mapping = body["mapping"]
    brief = mapping["proposedBrief"]
    assert brief["productSkuClusterId"] == voice_env.sku()
    assert brief["goal"] == "promo" and brief["occasion"] == "harbolnas_12_12"
    assert brief["claims"] == ["bisa bikin langsing"] and brief["useStorePhotos"] is True
    assert brief["voiceBriefId"] == body["voiceBriefId"]
    states = {s["field"]: s for s in mapping["fieldStates"]}
    assert states["channels"]["status"] == "from_settings" and brief["channels"]
    assert states["product"]["highlight"] is False
    assert body["status"] in ("mapped", "confirmed")
    usage = [e for e in voice_env.env.services.image_usage.entries if e.get("voiceBriefId")]
    assert {e["type"] for e in usage} == {"speech_usage", "text_usage"}
    assert all(e.get("credits", 0) == 0 for e in usage)


async def test_confirm_admit_provenance_and_single_use(voice_env):
    async with voice_env.client() as client:
        vb = await _mapped(voice_env, client)
        vb_id = vb["voiceBriefId"]
        brief = dict(vb["mapping"]["proposedBrief"])
        brief.update(claims=["camilan pedas favorit keluarga"], channels=["ig_feed_4x5"])
        brief.pop("imageEngine", None)
        open_fields = [s["field"] for s in vb["mapping"]["fieldStates"] if s["highlight"]]
        if open_fields:
            res = await client.post(
                f"/api/v1/voice-briefs/{vb_id}/confirmations",
                json={"items": [{"field": f, "action": "confirmed"} for f in open_fields]},
            )
            assert res.json()["status"] == "confirmed"
        res = await client.post("/api/v1/runs", json={"kind": "campaign", "input": brief})
        assert res.status_code == 202, res.text
        run_id = res.json()["runId"]
        again = await client.post("/api/v1/runs", json={"kind": "campaign", "input": brief})
        draft = await client.get(f"/api/v1/voice-briefs/{vb_id}")
    assert again.status_code == 409 and again.json()["error"]["code"] == "VOICE_BRIEF_USED"
    assert draft.json()["status"] == "used" and draft.json()["runId"] == run_id
    run = voice_env.env.runs.runs[(TENANT_A, run_id)]
    voice = run["campaign"]["voice"]
    assert voice["voiceBriefId"] == vb_id and voice["transcript"] == DEMO_SENTENCE
    assert "CLM-HEALTH-01" in voice["screening"]["ruleIds"]
    assert "audio" not in json.dumps(voice)
    async with voice_env.client() as client:
        await client.post(f"/api/v1/runs/{run_id}/cancel")


async def test_admission_refuses_unconfirmed(voice_env):
    voice_env.mapping = None
    async with voice_env.client() as client:
        await accept_consent(client)
        vb = (await upload(client)).json()
        doc = voice_env.repo.drafts[(TENANT_A, vb["voiceBriefId"])]
        doc["status"] = "mapped"
        doc["mapping"] = {"fieldStates": [{"field": "endDate", "status": "inferred",
                                           "highlight": True}]}
        brief = voice_env.cenv.brief(voiceBriefId=vb["voiceBriefId"])
        res = await client.post("/api/v1/runs", json={"kind": "campaign", "input": brief})
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "VOICE_BRIEF_UNCONFIRMED"
    assert res.json()["error"]["details"]["openHighlights"] == 1


async def test_edit_rescreens_and_clears_mapping(voice_env):
    async with voice_env.client() as client:
        vb = await _mapped(voice_env, client)
        res = await client.post(
            f"/api/v1/voice-briefs/{vb['voiceBriefId']}/transcript",
            json={"text": "Promo 12.12 sambal bawang, hubungi 081234567890"},
        )
    body = res.json()
    assert body["status"] == "screened" and body["transcript"]["edited"] is True
    assert "mapping" not in body and body["screening"]["findings"] == []
    assert "081234567890" not in body["transcript"]["text"]
    assert body["transcript"]["maskedSpans"][0]["kind"] == "phone"


async def test_discard_and_withdraw(voice_env):
    async with voice_env.client() as client:
        await accept_consent(client)
        vb = (await upload(client)).json()
        res = await client.delete("/api/v1/voice/consent")
        gone = await client.get(f"/api/v1/voice-briefs/{vb['voiceBriefId']}")
        retry = await upload(client, clientRequestId=str(uuid.uuid4()))
    assert res.status_code == 204 and gone.status_code == 404
    assert retry.json()["error"]["code"] == "VOICE_CONSENT_REQUIRED"
    entry = next(e for e in voice_env.env.audit.entries if e["action"] == "voice.consent_withdrawn")
    assert entry["after"]["draftsDeleted"] == 1


async def test_sample_refused_outside_demo(voice_env):
    async with voice_env.client() as client:
        await accept_consent(client)
        res = await upload(client, sample="true")
    assert res.status_code == 403 and res.json()["error"]["code"] == "VOICE_SAMPLE_FORBIDDEN"


async def test_demo_session_allowlist(voice_env):
    async with voice_env.env.client_for(DEMO_TENANT_ID, DEMO_USER_ID, demo=True) as client:
        await accept_consent(client)
        res = await upload(client, sample="true")
        assert res.status_code == 201, res.text
        vb_id = res.json()["voiceBriefId"]
        options = (await client.get("/api/v1/voice/options")).json()
        withdraw = await client.delete("/api/v1/voice/consent")
        discard = await client.delete(f"/api/v1/voice-briefs/{vb_id}")
    assert options["sampleAvailable"] is True and options["limits"]["dailyLimit"] == 60
    assert withdraw.status_code == 403 and withdraw.json()["error"]["code"] == "DEMO_READ_ONLY"
    assert discard.status_code == 204


async def test_daily_limit(voice_env):
    service = voice_env.service
    async with voice_env.client() as client:
        await accept_consent(client)
        ctx = voice_env.cenv.ctx()
        from app.voice.limits import jakarta_day

        for _ in range(service.limits.limits.tenant_daily):
            await voice_env.repo.increment_daily(ctx, jakarta_day())
        res = await upload(client)
    assert res.status_code == 429
    details = res.json()["error"]["details"]
    assert details["scope"] == "daily" and details["resetAt"].endswith("Z")


async def test_unsupported_format_refused_before_speech(voice_env):
    async with voice_env.client() as client:
        await accept_consent(client)
        res = await upload(client, tone(), mime="video/mp4")
    assert res.status_code == 415 and voice_env.speech.calls == []


async def test_admission_claim_and_release_when_run_missing(voice_env, monkeypatch):
    from app.core.errors import JrError
    from app.voice import service as voice_service

    monkeypatch.setattr(voice_service, "USED_VERIFY_SECONDS", 0.01)
    svc = voice_env.service
    ctx = voice_env.cenv.ctx()
    async with voice_env.client() as client:
        vb = await _mapped(voice_env, client)
    doc = voice_env.repo.drafts[(TENANT_A, vb["voiceBriefId"])]
    doc["status"] = "confirmed"
    await svc.admission_check(ctx, vb["voiceBriefId"])
    try:
        await svc.admission_check(ctx, vb["voiceBriefId"])
        raise AssertionError("second concurrent start must be refused")
    except JrError as exc:
        assert exc.code == "VOICE_BRIEF_USED"

    class NoRuns:
        async def get(self, _ctx, _run_id):
            raise JrError("NOT_FOUND")

    await svc.mark_used(ctx, vb["voiceBriefId"], "r-01MISSINGRUN00000000", NoRuns())
    assert voice_env.repo.drafts[(TENANT_A, vb["voiceBriefId"])]["status"] == "used"
    import asyncio

    await asyncio.gather(*svc._tasks)
    reverted = voice_env.repo.drafts[(TENANT_A, vb["voiceBriefId"])]
    assert reverted["status"] == "confirmed" and reverted["runId"] is None


async def test_rules_unavailable_is_reported(voice_env, monkeypatch):
    from app.campaign.hooks.rules import DefaultRules

    async def broken(*_a, **_k):
        raise RuntimeError("packs")

    monkeypatch.setattr(DefaultRules, "scan_text", broken)
    async with voice_env.client() as client:
        await accept_consent(client)
        vb = (await upload(client)).json()
        res = await client.post(
            f"/api/v1/voice-briefs/{vb['voiceBriefId']}/mapping", json={"touchedFields": []}
        )
    assert vb["status"] == "screen_unavailable"
    assert res.status_code == 503 and res.json()["error"]["code"] == "RULES_UNAVAILABLE"
