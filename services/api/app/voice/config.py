"""Voice brief configuration (T012, data-model section 6).

`config/voice.yaml` is validated against `contracts/voice/voice-config.v1.schema.json` at load; the
`VOICE_BRIEF_ENABLED` app setting is a kill switch that wins over `enabled`, and `draftTtlHours`
must equal the Cosmos `voice_briefs` container TTL (`VOICE_DRAFT_TTL_SECONDS`).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

SERVICE_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = SERVICE_ROOT.parent.parent
CONFIG_PATH = SERVICE_ROOT / "config" / "voice.yaml"
KIT_CHANNELS_PATH = SERVICE_ROOT / "config" / "voice_kit_channels.yaml"
SCHEMA_PATH = REPO_ROOT / "contracts" / "voice" / "voice-config.v1.schema.json"
# Cosmos `voice_briefs` defaultTtl (infra/modules/app/cosmos.bicep); drafts expire after 24 h.
VOICE_DRAFT_TTL_SECONDS = 86400


@dataclass(frozen=True)
class ProductMatch:
    accept: float
    margin: float
    fuzzy_min: int
    max_candidates: int


@dataclass(frozen=True)
class Limits:
    in_flight_per_user: int
    per_minute_per_user: int
    tenant_daily: int
    demo_tenant_daily: int
    idempotency_minutes: int


@dataclass(frozen=True)
class VoiceConfig:
    version: str
    enabled: bool
    max_seconds: int
    min_seconds: int
    max_bytes: int
    accepted_mime: tuple[str, ...]
    locales: tuple[str, ...]
    transcribe_timeout_s: float
    map_timeout_s: float
    transcript_max_chars: int
    highlight_threshold: float
    phrase_confidence_threshold: float
    low_transcript_confidence: float
    product_match: ProductMatch
    limits: Limits
    phrase_max: int
    marketplace_terms: tuple[str, ...]
    include_products: bool
    include_occasions: bool
    include_channels: bool
    amount_words: dict[str, tuple[str, int]]
    consent_version: str
    draft_ttl_hours: int
    kit_channels: dict[str, str] = field(default_factory=dict)
    kit_channel_fallback: tuple[str, ...] = ()
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def draft_ttl_seconds(self) -> int:
        return self.draft_ttl_hours * 3600


def _validate(data: dict[str, Any]) -> None:
    from jsonschema import Draft202012Validator

    if not SCHEMA_PATH.exists():
        # The api image is built from services/api only; CI validates voice.yaml against the
        # frozen schema (tests/contract/test_voice_contracts.py) and parse() needs every key.
        return
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    errors = sorted(Draft202012Validator(schema).iter_errors(data), key=lambda e: list(e.path))
    if errors:
        first = errors[0]
        where = "/".join(str(p) for p in first.path) or "(root)"
        raise ValueError(f"voice.yaml invalid at {where}: {first.message}")


def parse(data: dict[str, Any], kit: dict[str, Any] | None = None) -> VoiceConfig:
    _validate(data)
    if data["draftTtlHours"] * 3600 != VOICE_DRAFT_TTL_SECONDS:
        raise ValueError("voice.yaml draftTtlHours must equal the voice_briefs container TTL")
    pm, lim, pl = data["productMatch"], data["limits"], data["phraseList"]
    kit = kit or {}
    return VoiceConfig(
        version=str(data["version"]),
        enabled=bool(data["enabled"]),
        max_seconds=int(data["maxSeconds"]),
        min_seconds=int(data["minSeconds"]),
        max_bytes=int(data["maxBytes"]),
        accepted_mime=tuple(data["acceptedMime"]),
        locales=tuple(data["locales"]),
        transcribe_timeout_s=float(data["transcribeTimeoutS"]),
        map_timeout_s=float(data["mapTimeoutS"]),
        transcript_max_chars=int(data["transcriptMaxChars"]),
        highlight_threshold=float(data["highlightThreshold"]),
        phrase_confidence_threshold=float(data["phraseConfidenceThreshold"]),
        low_transcript_confidence=float(data["lowTranscriptConfidence"]),
        product_match=ProductMatch(
            accept=float(pm["accept"]),
            margin=float(pm["margin"]),
            fuzzy_min=int(pm["fuzzyMin"]),
            max_candidates=int(pm["maxCandidates"]),
        ),
        limits=Limits(
            in_flight_per_user=int(lim["inFlightPerUser"]),
            per_minute_per_user=int(lim["perMinutePerUser"]),
            tenant_daily=int(lim["tenantDaily"]),
            demo_tenant_daily=int(lim["demoTenantDaily"]),
            idempotency_minutes=int(lim["idempotencyMinutes"]),
        ),
        phrase_max=int(pl["max"]),
        marketplace_terms=tuple(pl["marketplaceTerms"]),
        include_products=bool(pl["includeProducts"]),
        include_occasions=bool(pl["includeOccasions"]),
        include_channels=bool(pl["includeChannels"]),
        amount_words={
            str(w["word"]).lower(): (str(w["kind"]), int(w["value"])) for w in data["amountWords"]
        },
        consent_version=str(data["consentVersion"]),
        draft_ttl_hours=int(data["draftTtlHours"]),
        kit_channels={str(k): str(v) for k, v in (kit.get("channels") or {}).items()},
        kit_channel_fallback=tuple(kit.get("fallback") or ()),
        raw=data,
    )


@lru_cache
def load_voice_config(path: str | None = None, kit_path: str | None = None) -> VoiceConfig:
    with Path(path or CONFIG_PATH).open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    with Path(kit_path or KIT_CHANNELS_PATH).open(encoding="utf-8") as handle:
        kit = yaml.safe_load(handle) or {}
    return parse(data, kit)
