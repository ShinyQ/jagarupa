"""Voice brief models (T013, data-model sections 1 to 5).

`BriefMapping` mirrors the frozen `contracts/voice/brief-mapping.v1.schema.json` exactly (strict
structured output: every property required, no nullable, sentinels `""`, `-1`, `false`). The draft
document is stored in Cosmos `voice_briefs`; `api_view` builds the `voice-brief.v1` response without
tenant or user ids.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field

VOICE_BRIEF_ID_PATTERN = r"^vb-[0-9A-Za-z]{10,40}$"
Locale = Literal["id-ID", "en-US"]
FieldStatus = Literal["said", "inferred", "from_settings", "missing", "not_supported"]
HighlightReason = Literal[
    "none", "inferred", "low_confidence", "low_speech_confidence", "ambiguous", "missing_required"
]
VoiceStatus = Literal[
    "transcribed",
    "screened",
    "blocked",
    "screen_unavailable",
    "mapping",
    "mapped",
    "map_failed",
    "confirmed",
    "used",
]
TERMINAL = frozenset({"used"})
BRIEF_FIELDS = (
    "product",
    "goal",
    "occasion",
    "occasionLabel",
    "promoType",
    "percent",
    "normalPriceIdr",
    "promoPriceIdr",
    "startDate",
    "endDate",
    "promoHeadline",
    "keyMessage",
    "channels",
    "facts",
    "claims",
    "useStorePhotos",
    "languages",
    "showHalalMark",
    "showRegistration",
    "presetId",
    "imageEngine",
)
MAPPING_OCCASIONS = (
    "",
    "none",
    "payday",
    "harbolnas_11_11",
    "harbolnas_12_12",
    "ramadan",
    "lebaran",
    "hut_ri_17_agustus",
    "natal",
    "imlek",
    "tahun_baru",
    "twin_9_9",
    "twin_10_10",
    "local_event",
)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


Confidence = Annotated[float, Field(ge=0, le=1)]
Quote = Annotated[str, Field(max_length=200)]


# brief-mapping.v1 (Brief agent structured output) -------------------------------------------


class ProductCandidateOut(_Strict):
    skuClusterId: str = Field(pattern=r"^sku-[0-9A-Za-z]{10,40}$")
    confidence: Confidence
    quote: Quote


class GoalOut(_Strict):
    value: Literal["", "promo", "new_product", "occasion"]
    status: FieldStatus
    confidence: Confidence
    quote: Quote


class OccasionOut(_Strict):
    value: Literal[
        "",
        "none",
        "payday",
        "harbolnas_11_11",
        "harbolnas_12_12",
        "ramadan",
        "lebaran",
        "hut_ri_17_agustus",
        "natal",
        "imlek",
        "tahun_baru",
        "twin_9_9",
        "twin_10_10",
        "local_event",
    ]
    status: FieldStatus
    confidence: Confidence
    quote: Quote


class TextOut40(_Strict):
    value: str = Field(max_length=40)
    status: FieldStatus
    confidence: Confidence
    quote: Quote


class PromoTypeOut(_Strict):
    value: Literal["", "none", "percent_discount", "price_cut", "free_shipping", "bundle"]
    status: FieldStatus
    confidence: Confidence
    quote: Quote


class PercentOut(_Strict):
    value: int = Field(ge=-1, le=100)
    status: FieldStatus
    confidence: Confidence
    quote: Quote


class AmountOut(_Strict):
    value: int = Field(ge=-1, le=1_000_000_000)
    status: FieldStatus
    confidence: Confidence
    quote: Quote


class DateOut(_Strict):
    value: str = Field(pattern=r"^$|^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
    status: FieldStatus
    confidence: Confidence
    quote: Quote


class TextOut80(_Strict):
    value: str = Field(max_length=80)
    status: FieldStatus
    confidence: Confidence
    quote: Quote


class TextOut120(_Strict):
    value: str = Field(max_length=120)
    status: FieldStatus
    confidence: Confidence
    quote: Quote


class ChannelItem(_Strict):
    value: str = Field(pattern=r"^[a-z][a-z0-9_]{2,40}$")
    confidence: Confidence
    quote: Quote


class TextItem(_Strict):
    value: str = Field(max_length=80)
    confidence: Confidence
    quote: Quote


class ChannelsOut(_Strict):
    status: FieldStatus
    items: list[ChannelItem] = Field(max_length=8)


class FactsOut(_Strict):
    status: FieldStatus
    items: list[TextItem] = Field(max_length=5)


class ClaimsOut(_Strict):
    status: FieldStatus
    items: list[TextItem] = Field(max_length=3)


class BoolOut(_Strict):
    value: bool
    status: FieldStatus
    confidence: Confidence
    quote: Quote


class RegistrationOut(_Strict):
    value: Literal["", "none", "PIRT", "BPOM_MD", "BPOM_ML", "BPOM_NA"]
    status: FieldStatus
    confidence: Confidence
    quote: Quote


NotUsableKind = Literal[
    "real_person",
    "second_product",
    "publishing",
    "scene_description",
    "image_engine",
    "style_request",
    "halal_without_certificate",
    "registration_not_on_file",
    "too_many_items",
    "other",
]


class NotUsableOut(_Strict):
    kind: NotUsableKind
    quote: Quote


class BriefMapping(_Strict):
    """Brief agent output for a voice transcript (contracts/voice/brief-mapping.v1)."""

    schemaVersion: Literal[1]
    productCandidates: list[ProductCandidateOut] = Field(max_length=3)
    goal: GoalOut
    occasion: OccasionOut
    occasionLabel: TextOut40
    promoType: PromoTypeOut
    percent: PercentOut
    normalPriceIdr: AmountOut
    promoPriceIdr: AmountOut
    startDate: DateOut
    endDate: DateOut
    promoHeadline: TextOut80
    keyMessage: TextOut120
    channels: ChannelsOut
    facts: FactsOut
    claims: ClaimsOut
    useStorePhotos: BoolOut
    englishCopy: BoolOut
    halalMarkRequested: BoolOut
    registrationRequested: RegistrationOut
    notUsable: list[NotUsableOut] = Field(max_length=10)


# Requests -------------------------------------------------------------------------------------


class VoiceConsentRequest(_Strict):
    version: str = Field(pattern=r"^voice-consent-[0-9]{4}\.[0-9]{1,2}\.[0-9]{1,3}$")
    language: Literal["id", "en"]


class TranscriptAccept(_Strict):
    text: str = Field(min_length=1, max_length=1000)


class TouchedField(_Strict):
    field: str = Field(max_length=40)
    value: str = Field(max_length=200)


class MappingRequest(_Strict):
    touchedFields: list[TouchedField] = Field(max_length=30)


class ConfirmationItem(_Strict):
    field: str = Field(max_length=40)
    action: Literal["confirmed", "edited"]


class ConfirmationsRequest(_Strict):
    items: list[ConfirmationItem] = Field(min_length=1, max_length=30)


# Responses (flat views; the full shapes are the frozen JSON Schemas) -------------------------


class _View(BaseModel):
    model_config = ConfigDict(extra="allow")


class VoiceOptionsView(_View):
    enabled: bool
    disabledReason: Literal["none", "feature_off", "limit_reached", "consent_withdrawn"]
    maxSeconds: int
    minSeconds: int
    maxBytes: int
    acceptedMime: list[str]
    locales: list[Locale]
    consent: dict[str, Any]
    limits: dict[str, Any]
    sampleAvailable: bool
    speechLocationLabel: str


class VoiceBriefView(_View):
    schemaVersion: Literal[1]
    voiceBriefId: str
    status: VoiceStatus
    createdAt: str
    expiresAt: str
    spokenLocale: Locale
    durationMs: int
    sample: bool
    transcript: dict[str, Any]
    screening: dict[str, Any]
    runId: str | None = None
    mapping: dict[str, Any] | None = None


def api_view(doc: dict[str, Any]) -> dict[str, Any]:
    """`voice-brief.v1` API view of a stored draft (no tenant, user, audio or usage)."""
    transcript = doc.get("transcript") or {}
    screenings = doc.get("screenings") or []
    latest = screenings[-1] if screenings else None
    view: dict[str, Any] = {
        "schemaVersion": 1,
        "voiceBriefId": doc["id"],
        "status": doc["status"],
        "createdAt": doc["createdAt"],
        "expiresAt": doc["expiresAt"],
        "spokenLocale": doc["spokenLocale"],
        "durationMs": int((doc.get("audio") or {}).get("durationMs") or 0),
        "sample": bool(doc.get("sample")),
        "transcript": {
            "text": transcript.get("current", ""),
            "edited": bool(transcript.get("edited")),
            "confidence": float(transcript.get("confidence") or 0.0),
            "lowConfidence": bool(transcript.get("lowConfidence")),
            "phrases": list(transcript.get("phrases") or []),
            "maskedSpans": list(transcript.get("maskedSpans") or []),
        },
        "screening": screening_view(latest),
    }
    if doc.get("runId"):
        view["runId"] = doc["runId"]
    mapping = doc.get("mapping")
    if mapping:
        confirmations = {c["field"]: c["action"] for c in doc.get("confirmations") or []}
        states = []
        for state in mapping.get("fieldStates") or []:
            item = dict(state)
            item["confirmed"] = confirmations.get(state["field"], "no")
            states.append(item)
        view["mapping"] = {
            "proposedBrief": mapping.get("proposedBrief") or {},
            "fieldStates": states,
            "productCandidates": list(mapping.get("productCandidates") or []),
            "notUsable": list(mapping.get("notUsable") or []),
            "degraded": bool(mapping.get("degraded")),
            "openHighlights": open_highlights(doc),
        }
    return view


def screening_view(screening: dict[str, Any] | None) -> dict[str, Any]:
    if not screening:
        return {
            "decision": "unavailable",
            "reasonCode": "G1_UNAVAILABLE",
            "gateVersion": "",
            "findings": [],
            "packVersions": [],
            "adviceLabel": False,
        }
    findings = list(screening.get("findings") or [])
    return {
        "decision": screening["decision"],
        "reasonCode": screening.get("reasonCode") or "",
        "gateVersion": screening.get("gateVersion") or "",
        "findings": findings,
        "packVersions": list(screening.get("packVersions") or []),
        "adviceLabel": any(f.get("verified") is False for f in findings),
    }


def open_highlights(doc: dict[str, Any]) -> int:
    mapping = doc.get("mapping") or {}
    done = {c["field"] for c in doc.get("confirmations") or []}
    return sum(
        1 for s in mapping.get("fieldStates") or [] if s.get("highlight") and s["field"] not in done
    )
