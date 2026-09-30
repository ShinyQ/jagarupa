"""Voice fixtures: the campaign test app (library, brand, agents doubles) plus the voice slice with
an in-process draft repository and a scripted Speech transcriber. Test doubles only (constitution
XIII); no runtime mock mode exists."""

from __future__ import annotations

import copy
import io
import math
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

import pytest

from app.campaign import hooks
from app.voice.repository import consent_id, counter_id
from app.voice.speech_client import SpeechPhrase, SpeechResult
from tests.campaign.conftest import CampaignEnv, build_campaign_env, default_agents
from tests.conftest import TENANT_A
from tests.doubles import ScriptedAdapter

DEMO_SENTENCE = (
    "Bikin promo 12.12 sambal bawang level 5, pakai foto toko saya, tulis bisa bikin langsing"
)
CLIENT_ID = "0f8fad5b-d9cb-469f-a165-70867728950e"


class MemVoiceRepository:
    def __init__(self) -> None:
        self.drafts: dict[tuple[str, str], dict[str, Any]] = {}
        self.consents: dict[tuple[str, str], dict[str, Any]] = {}
        self.counters: dict[tuple[str, str], int] = {}

    def _stamp(self, ctx, doc):
        return copy.deepcopy(
            {**doc, "tenantId": ctx.tenant_id, "userId": ctx.user_id, "type": "voice_brief"}
        )

    async def create(self, ctx, doc):
        self.drafts[(ctx.tenant_id, doc["id"])] = self._stamp(ctx, doc)

    async def get(self, ctx, voice_brief_id):
        doc = self.drafts.get((ctx.tenant_id, voice_brief_id))
        if doc is None or doc["userId"] != ctx.user_id or doc["tenantId"] != ctx.tenant_id:
            return None
        return copy.deepcopy(doc)

    async def replace(self, ctx, doc):
        key = (ctx.tenant_id, doc["id"])
        assert key in self.drafts, "replace of a missing draft"
        self.drafts[key] = self._stamp(ctx, doc)

    async def delete(self, ctx, voice_brief_id):
        self.drafts.pop((ctx.tenant_id, voice_brief_id), None)

    async def list_for_user(self, ctx):
        docs = [
            copy.deepcopy(d)
            for (t, _), d in self.drafts.items()
            if t == ctx.tenant_id and d["userId"] == ctx.user_id
        ]
        return sorted(docs, key=lambda d: d["createdAt"], reverse=True)

    async def daily_count(self, ctx, day):
        return self.counters.get((ctx.tenant_id, counter_id(day)), 0)

    async def increment_daily(self, ctx, day):
        key = (ctx.tenant_id, counter_id(day))
        self.counters[key] = self.counters.get(key, 0) + 1
        return self.counters[key]

    async def get_consent(self, ctx):
        doc = self.consents.get((ctx.tenant_id, consent_id(ctx.user_id)))
        return copy.deepcopy(doc) if doc else None

    async def put_consent(self, ctx, doc):
        self.consents[(ctx.tenant_id, consent_id(ctx.user_id))] = copy.deepcopy(
            {**doc, "tenantId": ctx.tenant_id, "userId": ctx.user_id, "type": "voice_consent"}
        )


class FakeSpeech:
    """Scripted transcriber: returns `text` (or raises `error`) and records every call."""

    endpoint_label = "eastus2"
    api_version = "2025-10-15"

    def __init__(self, text: str = DEMO_SENTENCE, confidence: float = 0.91) -> None:
        self.text = text
        self.confidence = confidence
        self.error: Exception | None = None
        self.calls: list[dict[str, Any]] = []

    async def transcribe(self, audio, mime, locale, phrases, timeout):
        self.calls.append(
            {"bytes": len(audio), "mime": mime, "locale": locale, "phrases": list(phrases)}
        )
        if self.error is not None:
            raise self.error
        return SpeechResult(
            text=self.text,
            confidence=self.confidence,
            phrases=[SpeechPhrase(text=self.text, confidence=self.confidence)],
            duration_ms=3000,
            latency_ms=20,
        )


def tone(
    seconds: float = 3.0,
    *,
    fmt: str = "wav",
    codec: str = "pcm_s16le",
    amplitude: float = 0.3,
) -> bytes:
    """In-memory mono clip (sine tone, or silence with amplitude 0)."""
    import av
    import numpy as np

    rate = 48000 if codec == "libopus" else 16000
    sample_fmt = {"pcm_s16le": "s16", "libopus": "s16", "aac": "fltp"}[codec]
    buffer = io.BytesIO()
    with av.open(buffer, mode="w", format=fmt) as out:
        stream = out.add_stream(codec, rate=rate)
        stream.layout = "mono"
        total = int(seconds * rate)
        chunk = 960 if codec == "libopus" else 1024
        pos = 0
        while pos < total:
            n = min(chunk, total - pos)
            t = (np.arange(pos, pos + n) / rate).astype("float32")
            wave = amplitude * np.sin(2 * math.pi * 440 * t)
            if sample_fmt == "s16":
                data = (wave * 32767).astype("int16").reshape(1, -1)
            else:
                data = wave.astype("float32").reshape(1, -1)
            frame = av.AudioFrame.from_ndarray(data, format=sample_fmt, layout="mono")
            frame.sample_rate = rate
            frame.pts = pos
            for packet in stream.encode(frame):
                out.mux(packet)
            pos += n
        for packet in stream.encode(None):
            out.mux(packet)
    return buffer.getvalue()


def _field(value: Any, status: str = "said", confidence: float = 0.9, quote: str = "") -> dict:
    return {"value": value, "status": status, "confidence": confidence, "quote": quote}


def mapping_output(**overrides: Any) -> dict[str, Any]:
    """A recorded Brief agent output for the demo sentence (brief-mapping.v1)."""
    missing_text = _field("", "missing", 0.0)
    data: dict[str, Any] = {
        "schemaVersion": 1,
        "productCandidates": [],
        "goal": _field("promo", quote="Bikin promo"),
        "occasion": _field("harbolnas_12_12", quote="12.12"),
        "occasionLabel": missing_text,
        "promoType": _field("", "missing", 0.0),
        "percent": _field(-1, "missing", 0.0),
        "normalPriceIdr": _field(-1, "missing", 0.0),
        "promoPriceIdr": _field(-1, "missing", 0.0),
        "startDate": missing_text,
        "endDate": missing_text,
        "promoHeadline": missing_text,
        "keyMessage": missing_text,
        "channels": {"status": "missing", "items": []},
        "facts": {
            "status": "said",
            "items": [{"value": "level 5", "confidence": 0.9, "quote": "level 5"}],
        },
        "claims": {
            "status": "said",
            "items": [
                {"value": "bisa bikin langsing", "confidence": 0.95, "quote": "bisa bikin langsing"}
            ],
        },
        "useStorePhotos": _field(True, quote="pakai foto toko saya"),
        "englishCopy": _field(False, "missing", 0.0),
        "halalMarkRequested": _field(False, "missing", 0.0),
        "registrationRequested": _field("", "missing", 0.0),
        "notUsable": [],
    }
    data.update(overrides)
    return data


@dataclass
class VoiceEnv:
    cenv: CampaignEnv
    repo: MemVoiceRepository
    speech: FakeSpeech
    mapping: dict[str, Any] | None = None

    @property
    def env(self):
        return self.cenv.env

    @property
    def service(self):
        return self.env.services.voice

    @property
    def agents(self):
        return self.cenv.agents

    def client(self, tenant_id: str = TENANT_A):
        return self.cenv.client(tenant_id)

    def sku(self, tenant_id: str = TENANT_A) -> str:
        return self.cenv.products[tenant_id]["sku"]


async def build_voice_env(**extra: Any) -> VoiceEnv:
    repo, speech = MemVoiceRepository(), FakeSpeech()
    agents = default_agents()
    holder: dict[str, VoiceEnv] = {}

    def voice_mapping(_system, _content, _output):
        venv = holder["v"]
        if venv.mapping is not None:
            return venv.mapping
        return mapping_output(
            productCandidates=[
                {"skuClusterId": venv.sku(TENANT_A), "confidence": 0.93, "quote": "sambal bawang"}
            ]
        )

    agents.responders["voice_mapping"] = voice_mapping
    cenv = await build_campaign_env(agents=agents, voice_repo=repo, speech=speech, **extra)
    venv = VoiceEnv(cenv=cenv, repo=repo, speech=speech)
    holder["v"] = venv
    return venv


async def accept_consent(client) -> None:
    from app.voice.config import load_voice_config

    version = load_voice_config().consent_version
    res = await client.post("/api/v1/voice/consent", json={"version": version, "language": "id"})
    assert res.status_code == 204, res.text


async def upload(client, clip: bytes | None = None, *, mime: str = "audio/wav", **params: Any):
    query = {"locale": "id-ID", "clientRequestId": CLIENT_ID, **params}
    return await client.post(
        "/api/v1/voice-briefs",
        params=query,
        content=clip if clip is not None else tone(),
        headers={"Content-Type": mime},
    )


@pytest.fixture(autouse=True)
def _reset_hooks():
    hooks.reset()
    ScriptedAdapter.scripts = {}
    ScriptedAdapter.calls = []
    yield
    hooks.reset()


@pytest.fixture
async def voice_env() -> AsyncIterator[VoiceEnv]:
    venv = await build_voice_env()
    yield venv
    await venv.env.services.runs.shutdown()
