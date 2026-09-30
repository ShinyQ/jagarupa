"""Voice brief service (T030, T036, T042, data-model section 2).

Synchronous, bounded steps outside the run system: create (validate audio, transcribe, mask,
screen), accept transcript (edit re-screens), map (Brief agent + code validation), confirm, discard
and the admission check used by the `campaign` run kind. Tenant and user come only from the
`TenantContext`; every read of a draft is scoped to the caller (other users and tenants get
`NOT_FOUND`). Audio lives only in the local variables of `create` and is dropped before screening.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

from app.core.errors import JrError
from app.core.ids import iso, ulid
from app.voice import audio as audio_mod
from app.voice import phrase_list, pii
from app.voice.limits import jakarta_day, next_reset
from app.voice.mapping import MappingInputs
from app.voice.models import TERMINAL, api_view, open_highlights
from app.voice.normalize import Defaults, brief_occasions, normalize
from app.voice.screening import text_hash
from app.voice.telemetry import set_attrs, voice_span

if TYPE_CHECKING:
    from app.campaign.deps import CampaignDeps
    from app.campaign.hooks.base import BrandContext
    from app.tenancy.audit import AuditWriter
    from app.tenancy.context import TenantContext
    from app.voice.config import VoiceConfig
    from app.voice.consent import VoiceConsentService
    from app.voice.limits import VoiceLimits
    from app.voice.mapping import BriefMapper
    from app.voice.repository import VoiceRepository
    from app.voice.screening import TranscriptScreening
    from app.voice.speech_client import SpeechTranscriber

logger = logging.getLogger(__name__)

SPEECH_USAGE_TYPE = "speech_usage"
# Estimate for the usage ledger only (fast transcription list price per audio hour).
SPEECH_USD_PER_HOUR = 0.36
MAX_SCREENINGS = 20
EDITABLE = frozenset(
    {
        "transcribed",
        "screened",
        "blocked",
        "screen_unavailable",
        "mapped",
        "map_failed",
        "confirmed",
    }
)
MAPPABLE = frozenset({"screened", "map_failed"})
NOISE_ONLY = frozenset({"", "...", "[noise]", "[music]"})
# Admission claim window: covers before_admit to after_admit of one start (single replica).
CLAIM_SECONDS = 15.0
# Delay before checking that the run document of a used draft really exists.
USED_VERIFY_SECONDS = 3.0


def _unavailable_code(screening: dict[str, Any] | None) -> str:
    if screening and screening.get("reasonCode") == "RULES_UNAVAILABLE":
        return "RULES_UNAVAILABLE"
    return "G1_UNAVAILABLE"


def _expired(doc: dict[str, Any]) -> bool:
    expires = doc.get("expiresAt")
    if not expires:
        return False
    return datetime.fromisoformat(str(expires).replace("Z", "+00:00")) <= datetime.now(UTC)


def _phrase_spans(text: str, phrases: list[Any], limit: int = 200) -> list[dict[str, Any]]:
    """Offsets of the recognized phrases in the (masked) transcript, in order."""
    out: list[dict[str, Any]] = []
    cursor = 0
    lowered = text.lower()
    for phrase in phrases:
        needle = phrase.text.strip().lower()
        if not needle:
            continue
        at = lowered.find(needle, cursor)
        if at < 0:
            continue
        out.append(
            {"start": at, "end": at + len(needle), "confidence": round(float(phrase.confidence), 3)}
        )
        cursor = at + len(needle)
        if len(out) >= limit:
            break
    return out


@dataclass
class CreateResult:
    view: dict[str, Any]
    repeat: bool


class VoiceBriefService:
    def __init__(
        self,
        *,
        config: VoiceConfig,
        enabled: bool,
        repo: VoiceRepository,
        speech: SpeechTranscriber | None,
        screening: TranscriptScreening,
        mapper: BriefMapper | None,
        consent: VoiceConsentService,
        limits: VoiceLimits,
        audit: AuditWriter,
        usage: Any = None,
        campaign: CampaignDeps | None = None,
        speech_location_label: str = "eastus2",
    ) -> None:
        self.config = config
        self._enabled = enabled
        self.repo = repo
        self.speech = speech
        self.screening = screening
        self.mapper = mapper
        self.consent = consent
        self.limits = limits
        self.audit = audit
        self.usage = usage
        self.campaign = campaign
        self.speech_location_label = speech_location_label
        self._claims: dict[tuple[str, str], float] = {}
        self._tasks: set[asyncio.Task[Any]] = set()

    # Availability ------------------------------------------------------------------------------

    @property
    def enabled(self) -> bool:
        return self._enabled and self.config.enabled and self.speech is not None

    def _require_enabled(self) -> None:
        if not self.enabled:
            raise JrError("VOICE_DISABLED")

    async def options(self, ctx: TenantContext) -> dict[str, Any]:
        consent = await self.consent.state(ctx)
        used = await self.repo.daily_count(ctx, jakarta_day())
        limit = self.limits.daily_limit(ctx)
        reason = "none"
        if not self.enabled:
            reason = "feature_off"
        elif consent["withdrawn"]:
            reason = "consent_withdrawn"
        elif used >= limit:
            reason = "limit_reached"
        return {
            "enabled": reason == "none",
            "disabledReason": reason,
            "maxSeconds": self.config.max_seconds,
            "minSeconds": self.config.min_seconds,
            "maxBytes": self.config.max_bytes,
            "acceptedMime": list(self.config.accepted_mime),
            "locales": list(self.config.locales),
            "consent": {
                "currentVersion": consent["currentVersion"],
                "accepted": consent["accepted"],
                "acceptedVersion": consent["acceptedVersion"],
            },
            "limits": {"dailyLimit": limit, "dailyUsed": used, "resetAt": next_reset()},
            "sampleAvailable": bool(ctx.demo),
            "speechLocationLabel": self.speech_location_label[:40],
        }

    # Shared context ----------------------------------------------------------------------------

    async def _brand(self, ctx: TenantContext) -> BrandContext | None:
        from app.campaign.options import brand_or_none

        try:
            return await brand_or_none(ctx)
        except LookupError:
            return None

    async def _products(self, ctx: TenantContext, brand_ready: bool) -> list[dict[str, Any]]:
        """The caller tenant's products only (FR-023, FR-053)."""
        if self.campaign is None:
            return []
        from app.campaign.options import products

        items = await products(self.campaign, ctx, brand_ready)
        return [p for p in items if str(p.get("skuClusterId", "")).startswith("sku-")]

    async def _load(self, ctx: TenantContext, voice_brief_id: str) -> dict[str, Any]:
        doc = await self.repo.get(ctx, voice_brief_id)
        if doc is None or _expired(doc):
            raise JrError("NOT_FOUND")
        return doc

    async def _save(self, ctx: TenantContext, doc: dict[str, Any]) -> None:
        doc["updatedAt"] = iso()
        await self.repo.replace(ctx, doc)

    async def _speech_usage(
        self, ctx: TenantContext, voice_brief_id: str, seconds: float
    ) -> dict[str, Any]:
        usd = round(seconds / 3600 * SPEECH_USD_PER_HOUR, 6)
        entry = {
            "id": f"su-{ulid()}",
            "type": SPEECH_USAGE_TYPE,
            "voiceBriefId": voice_brief_id,
            "seconds": round(seconds, 2),
            "region": self.speech_location_label,
            "usd": usd,
            "credits": 0,
            "createdAt": iso(),
        }
        if self.usage is not None:
            try:
                await self.usage.add(ctx, entry)
            except Exception:  # noqa: BLE001 - usage never fails the step
                logger.warning("speech usage entry failed")
        return {"speechSeconds": round(seconds, 2), "usd": usd}

    async def _screen(
        self, ctx: TenantContext, doc: dict[str, Any], sample: bool
    ) -> dict[str, Any]:
        text = doc["transcript"]["current"]
        with voice_span("screen", ctx, jagarupa__voice_brief=doc["id"]) as span:
            brand = await self._brand(ctx)
            locale = "en" if doc.get("spokenLocale") == "en-US" else "id"
            record = await self.screening.screen(ctx, text, brand, None, locale)
            set_attrs(
                span,
                jagarupa__outcome=record["decision"],
                jagarupa__reason_code=record["reasonCode"] or "none",
                jagarupa__findings=len(record["findings"]),
            )
        screenings = list(doc.get("screenings") or [])
        if len(screenings) >= MAX_SCREENINGS:
            raise JrError("VOICE_BRIEF_STATE", details={"status": doc["status"]})
        screenings.append(record)
        doc["screenings"] = screenings
        doc["status"] = {
            "allow": "screened",
            "block": "blocked",
            "unavailable": "screen_unavailable",
        }[record["decision"]]
        if record["decision"] == "block":
            await self.audit.record(
                ctx,
                "voice.input_blocked",
                target=f"voice_brief:{doc['id']}",
                after={
                    "voiceBriefId": doc["id"],
                    "reasonCode": record["reasonCode"],
                    "gateVersion": record["gateVersion"],
                    "sample": sample,
                },
            )
        return record

    # Create ------------------------------------------------------------------------------------

    async def create(
        self,
        ctx: TenantContext,
        data: bytes,
        content_type: str | None,
        *,
        locale: str,
        client_request_id: str,
        sample: bool = False,
        replaces: str | None = None,
    ) -> CreateResult:
        self._require_enabled()
        if sample and not ctx.demo:
            raise JrError("VOICE_SAMPLE_FORBIDDEN")
        await self.consent.require(ctx)
        if locale not in self.config.locales:
            raise JrError("VALIDATION_ERROR", details={"fields": {"locale": "unsupported"}})
        known = self.limits.remembered(ctx, client_request_id)
        if known:
            doc = await self.repo.get(ctx, known)
            if doc is not None and not _expired(doc):
                return CreateResult(api_view(doc), repeat=True)
        previous: dict[str, Any] | None = None
        if replaces:
            previous = await self._load(ctx, replaces)
            if previous.get("replaces") or previous.get("replacedOnce"):
                raise JrError("VOICE_BRIEF_STATE", details={"status": previous["status"]})
        voice_brief_id = f"vb-{ulid()}"
        with (
            voice_span(
                "upload",
                ctx,
                jagarupa__voice_brief=voice_brief_id,
                jagarupa__locale=locale,
                jagarupa__sample=sample,
            ) as span,
            self.limits.in_flight(ctx),
        ):
            day = jakarta_day()
            self.limits.check_daily(ctx, await self.repo.daily_count(ctx, day))
            decoded = audio_mod.validate(
                data,
                content_type,
                accepted=self.config.accepted_mime,
                max_bytes=self.config.max_bytes,
                min_seconds=self.config.min_seconds,
                max_seconds=self.config.max_seconds,
            )
            del data
            self.limits.check_minute(ctx)
            brand = await self._brand(ctx)
            products = await self._products(ctx, brand is not None)
            phrases = phrase_list.build(self.config, products, None)
            assert self.speech is not None
            try:
                with voice_span(
                    "transcribe",
                    ctx,
                    jagarupa__voice_brief=voice_brief_id,
                    jagarupa__duration_ms=decoded.duration_ms,
                ) as tspan:
                    result = await self.speech.transcribe(
                        decoded.data,
                        decoded.mime,
                        locale,
                        phrases,
                        self.config.transcribe_timeout_s,
                    )
                    set_attrs(
                        tspan,
                        jagarupa__latency_ms=result.latency_ms,
                        jagarupa__retries=result.retries,
                    )
            finally:
                audio_meta = {
                    "durationMs": decoded.duration_ms,
                    "inputMime": decoded.input_mime,
                    "transcoded": decoded.transcoded,
                    "bytes": decoded.bytes_in,
                }
                decoded.data = b""
                del decoded
            text = " ".join(result.text.split())
            if text.lower() in NOISE_ONLY or not any(c.isalnum() for c in text):
                raise JrError("VOICE_NO_SPEECH")
            text = text[: self.config.transcript_max_chars]
            masked, masked_spans = pii.mask(text)
            await self.repo.increment_daily(ctx, day)
            usage = await self._speech_usage(ctx, voice_brief_id, audio_meta["durationMs"] / 1000)
            # One voice brief per user: a newer upload discards the older open drafts.
            for older in await self.repo.list_for_user(ctx):
                if older.get("status") not in TERMINAL and older["id"] != voice_brief_id:
                    await self.repo.delete(ctx, older["id"])
            now = datetime.now(UTC)
            confidence = float(result.confidence)
            doc: dict[str, Any] = {
                "id": voice_brief_id,
                "status": "transcribed",
                "createdAt": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "updatedAt": iso(),
                "expiresAt": (now + timedelta(hours=self.config.draft_ttl_hours)).strftime(
                    "%Y-%m-%dT%H:%M:%SZ"
                ),
                "clientRequestId": client_request_id,
                "replaces": replaces,
                "sample": sample,
                "spokenLocale": locale,
                "audio": audio_meta,
                "speech": {
                    "endpointLabel": self.speech.endpoint_label,
                    "region": self.speech_location_label,
                    "apiVersion": self.speech.api_version,
                    "latencyMs": result.latency_ms,
                    "retries": result.retries,
                    "phraseListSize": result.phrase_list_size,
                },
                "transcript": {
                    "original": masked,
                    "current": masked,
                    "edited": False,
                    "confidence": round(confidence, 3),
                    "lowConfidence": confidence < self.config.low_transcript_confidence,
                    "phrases": _phrase_spans(masked, result.phrases),
                    "maskedSpans": masked_spans,
                },
                "screenings": [],
                "mapping": None,
                "confirmations": [],
                "runId": None,
                "usage": {**usage, "inputTokens": 0, "outputTokens": 0, "reasoningTokens": 0},
            }
            await self._screen(ctx, doc, sample)
            await self.repo.create(ctx, doc)
            if previous is not None:
                previous_doc = await self.repo.get(ctx, previous["id"])
                if previous_doc is not None:
                    await self.repo.delete(ctx, previous["id"])
            self.limits.remember(ctx, client_request_id, voice_brief_id)
            set_attrs(
                span,
                jagarupa__outcome=doc["status"],
                jagarupa__duration_ms=audio_meta["durationMs"],
                jagarupa__chars=len(masked),
            )
        return CreateResult(api_view(doc), repeat=False)

    # Reads -------------------------------------------------------------------------------------

    async def get(self, ctx: TenantContext, voice_brief_id: str) -> dict[str, Any]:
        return api_view(await self._load(ctx, voice_brief_id))

    async def current(self, ctx: TenantContext) -> dict[str, Any]:
        for doc in await self.repo.list_for_user(ctx):
            if doc.get("status") not in TERMINAL and not _expired(doc):
                return api_view(doc)
        raise JrError("NOT_FOUND")

    async def discard(self, ctx: TenantContext, voice_brief_id: str) -> None:
        doc = await self._load(ctx, voice_brief_id)
        if doc["status"] == "used":
            raise JrError("VOICE_BRIEF_USED", details={"runId": doc.get("runId")})
        await self.repo.delete(ctx, voice_brief_id)

    # Transcript --------------------------------------------------------------------------------

    async def accept_transcript(
        self, ctx: TenantContext, voice_brief_id: str, text: str
    ) -> dict[str, Any]:
        doc = await self._load(ctx, voice_brief_id)
        if doc["status"] not in EDITABLE:
            raise JrError("VOICE_BRIEF_STATE", details={"status": doc["status"]})
        clean = " ".join(text.split())[: self.config.transcript_max_chars]
        if not clean:
            raise JrError("VALIDATION_ERROR", details={"fields": {"text": "required"}})
        masked, spans = pii.mask(clean)
        transcript = doc["transcript"]
        latest = (doc.get("screenings") or [None])[-1]
        unchanged = masked == transcript["current"]
        if unchanged and latest and latest["decision"] != "unavailable":
            if latest["textHash"] == text_hash(masked):
                return api_view(doc)
        if not unchanged:
            transcript["current"] = masked
            transcript["edited"] = masked != transcript["original"]
            transcript["maskedSpans"] = spans
            transcript["phrases"] = [] if transcript["edited"] else transcript.get("phrases", [])
            doc["mapping"] = None
            doc["confirmations"] = []
        await self._screen(ctx, doc, bool(doc.get("sample")))
        await self._save(ctx, doc)
        return api_view(doc)

    # Mapping -----------------------------------------------------------------------------------

    def _defaults(self, ctx: TenantContext, brand: BrandContext | None, kit: list[str]) -> Defaults:
        mapped = [self.config.kit_channels[c] for c in kit if c in self.config.kit_channels]
        channels = list(dict.fromkeys(mapped)) or list(self.config.kit_channel_fallback)
        engine = getattr(getattr(ctx.tenant, "settings", None), "image_engine_default", None)
        return Defaults(
            channels=channels,
            preset_id=(brand.default_preset if brand else None) or "auto",
            image_engine=engine,
        )

    async def _kit(self, ctx: TenantContext) -> tuple[list[str], str | None]:
        """Brand Kit channels and brand name from the resolved 004 kit (caller tenant)."""
        if self.campaign is None or self.campaign.brand is None:
            return [], None
        try:
            resolved = await self.campaign.brand.resolve(ctx)
        except JrError:
            return [], None
        profile = (resolved or {}).get("profile") or {}
        return list(profile.get("channels") or []), profile.get("name")

    async def map(
        self, ctx: TenantContext, voice_brief_id: str, touched: dict[str, str]
    ) -> dict[str, Any]:
        doc = await self._load(ctx, voice_brief_id)
        if doc["status"] not in MAPPABLE:
            latest = (doc.get("screenings") or [None])[-1]
            if doc["status"] == "blocked" and latest:
                raise JrError(
                    "INPUT_BLOCKED",
                    details={"reasonCode": latest["reasonCode"], "stage": "G1"},
                )
            if doc["status"] == "screen_unavailable" and latest:
                raise JrError(_unavailable_code(latest))
            raise JrError("VOICE_BRIEF_STATE", details={"status": doc["status"]})
        latest = (doc.get("screenings") or [None])[-1]
        if latest is None or latest["decision"] == "unavailable":
            raise JrError(_unavailable_code(latest))
        if latest["decision"] == "block":
            raise JrError(
                "INPUT_BLOCKED", details={"reasonCode": latest["reasonCode"], "stage": "G1"}
            )
        text = doc["transcript"]["current"]
        if latest["textHash"] != text_hash(text):
            raise JrError("VOICE_BRIEF_STATE", details={"status": doc["status"]})
        if self.mapper is None or self.campaign is None:
            raise JrError("VOICE_MAPPING_FAILED")
        from app.campaign.admission import today_jakarta
        from app.campaign.config import channel_packs
        from app.campaign.profile import load_brief_catalog

        doc["status"] = "mapping"
        await self._save(ctx, doc)
        with voice_span("map", ctx, jagarupa__voice_brief=voice_brief_id) as span:
            brand = await self._brand(ctx)
            products = await self._products(ctx, brand is not None)
            kit_channels, brand_name = await self._kit(ctx)
            catalog = load_brief_catalog()
            occasions = [o["id"] for o in catalog["occasions"] if o["id"] in brief_occasions()]
            inputs = MappingInputs(
                text=text,
                today=today_jakarta().isoformat(),
                products=products,
                kit_channels=kit_channels,
                channel_ids=list(channel_packs().keys()),
                goals=[g["id"] for g in catalog["goals"]],
                occasions=occasions,
                promo_types=[p["id"] for p in catalog["promoTypes"]],
                register=brand.register if brand else None,
                brand_name=brand_name,
            )
            try:
                outcome = await self.mapper.map(ctx, voice_brief_id, inputs)
            except JrError:
                doc["status"] = "map_failed"
                await self._save(ctx, doc)
                set_attrs(span, jagarupa__outcome="map_failed")
                raise
            phrase_threshold = self.config.phrase_confidence_threshold
            low = [
                (p["start"], p["end"])
                for p in doc["transcript"].get("phrases") or []
                if float(p.get("confidence", 1.0)) < phrase_threshold
            ]
            result = normalize(
                outcome.mapping,
                inputs,
                config=self.config,
                defaults=self._defaults(ctx, brand, kit_channels),
                voice_brief_id=voice_brief_id,
                scan_findings=latest.get("findings") or [],
                low_spans=low,
                touched=touched,
            )
            usage = outcome.result.usage
            doc["mapping"] = {
                "at": iso(),
                "textHash": latest["textHash"],
                "deployment": outcome.result.deployment,
                "effort": outcome.result.effort,
                "degraded": outcome.result.degraded,
                "latencyMs": outcome.result.duration_ms,
                "repaired": int(usage.get("calls", 1)) > 1,
                "proposedBrief": result.proposed_brief,
                "fieldStates": result.field_states,
                "productCandidates": result.product_candidates,
                "notUsable": result.not_usable,
            }
            doc["confirmations"] = []
            doc_usage = doc.setdefault("usage", {})
            for key in ("inputTokens", "outputTokens", "reasoningTokens"):
                doc_usage[key] = int(doc_usage.get(key, 0)) + int(usage.get(key, 0))
            doc["status"] = "confirmed" if open_highlights(doc) == 0 else "mapped"
            await self._save(ctx, doc)
            set_attrs(
                span,
                jagarupa__outcome=doc["status"],
                jagarupa__deployment=outcome.result.deployment,
                jagarupa__effort=outcome.result.effort,
                jagarupa__degraded=outcome.result.degraded,
                jagarupa__latency_ms=outcome.result.duration_ms,
                jagarupa__open_highlights=open_highlights(doc),
                gen_ai__usage__input_tokens=usage.get("inputTokens", 0),
                gen_ai__usage__output_tokens=usage.get("outputTokens", 0),
                gen_ai__usage__reasoning_tokens=usage.get("reasoningTokens", 0),
            )
        return api_view(doc)

    # Confirmations -----------------------------------------------------------------------------

    async def confirm(
        self, ctx: TenantContext, voice_brief_id: str, items: list[dict[str, str]]
    ) -> dict[str, Any]:
        doc = await self._load(ctx, voice_brief_id)
        if doc["status"] not in ("mapped", "confirmed"):
            raise JrError("VOICE_BRIEF_STATE", details={"status": doc["status"]})
        fields = {s["field"] for s in (doc.get("mapping") or {}).get("fieldStates") or []}
        unknown = [i["field"] for i in items if i["field"] not in fields]
        if unknown:
            raise JrError("VALIDATION_ERROR", details={"fields": {"items": "unknown_field"}})
        with voice_span("confirm", ctx, jagarupa__voice_brief=voice_brief_id) as span:
            current = {c["field"]: c for c in doc.get("confirmations") or []}
            at = iso()
            for item in items:
                current[item["field"]] = {
                    "field": item["field"],
                    "action": item["action"],
                    "at": at,
                }
            doc["confirmations"] = list(current.values())
            doc["status"] = "confirmed" if open_highlights(doc) == 0 else "mapped"
            await self._save(ctx, doc)
            set_attrs(span, jagarupa__open_highlights=open_highlights(doc))
        return api_view(doc)

    # Admission (006 campaign kind) --------------------------------------------------------------

    async def admission_check(self, ctx: TenantContext, voice_brief_id: str) -> dict[str, Any]:
        """FR-035, FR-036: the caller's confirmed, unused, unexpired draft; returns the
        `campaign.voice` provenance for the run document (no audio)."""
        doc = await self._load(ctx, voice_brief_id)
        if doc["status"] == "used":
            raise JrError("VOICE_BRIEF_USED", details={"runId": doc.get("runId")})
        if doc["status"] != "confirmed":
            raise JrError(
                "VOICE_BRIEF_UNCONFIRMED", details={"openHighlights": open_highlights(doc)}
            )
        # One start at a time per draft: a concurrent start (double tap, second tab) is refused
        # until this admission finishes (FR-037).
        now = time.monotonic()
        for key, at in list(self._claims.items()):
            if now - at > CLAIM_SECONDS:
                self._claims.pop(key, None)
        key = (ctx.tenant_id, voice_brief_id)
        if key in self._claims:
            raise JrError("VOICE_BRIEF_USED", details={"runId": None})
        self._claims[key] = now
        return provenance(doc)

    async def mark_used(
        self, ctx: TenantContext, voice_brief_id: str, run_id: str, runs: Any = None
    ) -> None:
        """Mark the draft used by `run_id`; when `runs` is given, revert to `confirmed` if the run
        document never got written (admission failed after this call)."""
        try:
            doc = await self.repo.get(ctx, voice_brief_id)
            if doc is None:
                return
            doc["status"] = "used"
            doc["runId"] = run_id
            await self._save(ctx, doc)
        finally:
            self._claims.pop((ctx.tenant_id, voice_brief_id), None)
        if runs is not None:
            task = asyncio.create_task(self._verify_used(ctx, voice_brief_id, run_id, runs))
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)

    async def _verify_used(
        self, ctx: TenantContext, voice_brief_id: str, run_id: str, runs: Any
    ) -> None:
        await asyncio.sleep(USED_VERIFY_SECONDS)
        try:
            await runs.get(ctx, run_id)
            return
        except JrError as exc:
            if exc.code != "NOT_FOUND":
                return
        except Exception:  # noqa: BLE001 - cannot tell; keep the draft used
            return
        doc = await self.repo.get(ctx, voice_brief_id)
        if doc is not None and doc.get("status") == "used" and doc.get("runId") == run_id:
            doc["status"] = "confirmed"
            doc["runId"] = None
            await self._save(ctx, doc)
            logger.warning("voice brief released: run was not created")


def provenance(doc: dict[str, Any]) -> dict[str, Any]:
    latest = (doc.get("screenings") or [{}])[-1]
    confirmations = {c["field"]: c["action"] for c in doc.get("confirmations") or []}
    fields = []
    for state in (doc.get("mapping") or {}).get("fieldStates") or []:
        name = state["field"]
        if name in confirmations:
            action = confirmations[name]
        elif state["status"] == "from_settings":
            action = "accepted_default"
        else:
            action = "accepted"
        fields.append({"field": name, "status": state["status"], "action": action})
    return {
        "voiceBriefId": doc["id"],
        "transcript": doc["transcript"]["current"],
        "edited": bool(doc["transcript"].get("edited")),
        "spokenLocale": doc["spokenLocale"],
        "durationMs": int((doc.get("audio") or {}).get("durationMs") or 0),
        "sample": bool(doc.get("sample")),
        "screening": {
            "decision": latest.get("decision", "allow"),
            "reasonCode": latest.get("reasonCode", ""),
            "gateVersion": latest.get("gateVersion", ""),
            "ruleIds": list(dict.fromkeys(f["ruleId"] for f in latest.get("findings") or [])),
            "packVersions": list(latest.get("packVersions") or []),
        },
        "fields": fields,
        "degraded": bool((doc.get("mapping") or {}).get("degraded")),
    }
