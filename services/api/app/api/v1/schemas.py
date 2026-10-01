"""Response and request schemas for /api/v1 (contracts/openapi.yaml)."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.campaign.models import (
    CANDIDATE_ID_PATTERN,
    RUN_ID_PATTERN,
    CampaignBrief,
    PrecheckFinding,
)
from app.tenancy.models import Permission

Locale = Literal["id", "en"]


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    version: str | None = None


class TenantSettingsOut(BaseModel):
    imageEngineDefault: str
    imageEnginesAllowed: list[str] = Field(min_length=1)
    imageAutoFallback: bool = Field(
        default=True, description="Fallback consent; unset means the platform default (on)"
    )
    locale: Locale

    @field_validator("imageAutoFallback", mode="before")
    @classmethod
    def _unset_is_default(cls, value: object) -> object:
        return True if value is None else value


class TenantSettingsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"minProperties": 1})

    imageEngineDefault: str | None = None
    imageEnginesAllowed: list[str] | None = Field(default=None, min_length=1)
    imageAutoFallback: bool | None = None
    locale: Locale | None = None

    def changes(self) -> dict:
        return self.model_dump(exclude_none=True)


class TenantOut(BaseModel):
    tenantId: str
    displayName: str
    plan: Literal["free", "demo"]
    status: Literal["active", "suspended"]
    demo: bool
    settings: TenantSettingsOut


class MeResponse(BaseModel):
    userId: str
    displayName: str
    email: str | None = None
    demo: bool
    activeTenant: TenantOut
    roles: list[Literal["owner"]]
    permissions: list[Permission] = []


class IdentityResolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: Literal["entra", "demo"]
    issuer: str = Field(min_length=1, max_length=512)
    subject: str = Field(min_length=1, max_length=256)
    email: str = Field(max_length=320)
    emailVerified: bool
    displayName: str = Field(max_length=200)


class IdentityResolveResponse(BaseModel):
    userId: str
    activeTenantId: str | None = Field(description="null means no access")
    provisioned: bool = Field(description="true when an allowlisted seller tenant was created now")


class PasswordLoginRequest(BaseModel):
    """Seeded email + password sign-in (001 FR-005a); never logged, never echoed."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=256)
    clientIp: str | None = Field(
        default=None,
        max_length=64,
        description="Client address seen by the web tier; rate limit key only",
    )


class PasswordLoginResponse(BaseModel):
    userId: str
    activeTenantId: str | None = Field(description="null means no seller tenant")
    email: str
    displayName: str


class DemoRefusal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    method: Literal["POST", "PUT", "PATCH", "DELETE"]
    path: str = Field(max_length=200)


EngineIdStr = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9.-]{2,40}$")]


class CostEstimateOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    engineId: EngineIdStr
    credits: int = Field(ge=0, description="Maximum plan (refines at the iteration cap)")
    idr: int = Field(ge=0, description="Typical plan (expected refines), rounded up to Rp10")
    usd: float = Field(ge=0)
    approximate: bool
    priceTableVersion: str


class ImageEngine(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: EngineIdStr
    labelKey: str
    speedBadge: Literal["fast", "standard", "slow"]
    capabilityBadges: list[
        Literal[
            "edit_precise",
            "product_reference",
            "multi_reference",
            "mask",
            "native_story_size",
            "text_rendering",
            "preview",
            "experimental",
        ]
    ]
    maxReferenceImages: int | None = Field(default=None, ge=0)
    preview: bool
    parityStatus: Literal["measured", "unmeasured"]
    allowed: bool
    isDefault: bool
    availability: Literal["available", "not_deployed", "no_quota"]
    estimate: CostEstimateOut


class ImageEngineList(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[ImageEngine]
    effectiveDefault: EngineIdStr
    autoFallback: bool = Field(description="Tenant setting imageAutoFallback (effective)")
    autoFallbackPlatform: bool = Field(description="IMAGE_AUTO_FALLBACK")
    settingsNotice: Literal["engine_default_unavailable", "engine_allowed_unavailable"] | None


class RenderTargetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ratio: str = Field(pattern=r"^[0-9]+(\.[0-9]+)?:[0-9]+(\.[0-9]+)?$")
    width: int = Field(ge=64, le=4000)
    height: int = Field(ge=64, le=4000)
    genWidth: int | None = Field(default=None, ge=64, le=4000)
    genHeight: int | None = Field(default=None, ge=64, le=4000)


class RenderPlanInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    targets: list[RenderTargetIn] = Field(min_length=1, max_length=8)
    draftsPerTarget: int = Field(default=2, ge=0, le=4)
    finalsPerTarget: int = Field(default=1, ge=0, le=4)
    referenceImages: int = Field(default=0, ge=0, le=16)


class EstimateList(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[CostEstimateOut]
    fxIdrPerUsd: int


class ProbeScene(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9-]{3,40}$")
    labelKey: str
    ratios: list[Literal["1:1", "4:5", "9:16"]]


class ProbeSceneList(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[ProbeScene]


class GenerationTarget(BaseModel):
    model_config = ConfigDict(extra="forbid")

    width: int
    height: int


class GenerationSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    generationId: str = Field(pattern=r"^g-[0-9A-Za-z]{10,40}$")
    engineId: EngineIdStr
    fallbackFrom: str | None = None
    stage: Literal["draft", "refine", "final", "probe"]
    operation: Literal["generate", "edit"]
    quality: Literal["low", "medium", "fixed"]
    target: GenerationTarget
    status: Literal["pending", "succeeded", "discarded", "failed"]
    safetyAction: Literal["pass", "needs_review", "discarded", "not_required"]
    c2paManifestPresent: bool | None = None
    costIdr: int = Field(ge=0)
    createdAt: str


class GenerationList(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[GenerationSummary]


class ReadLink(BaseModel):
    model_config = ConfigDict(extra="forbid")

    url: str
    expiresAt: str


class CreditEntry(BaseModel):
    entryType: Literal["grant", "reserve", "settle", "refund", "adjust"]
    amount: int
    runId: str | None = None
    reason: str = ""
    createdAt: str


class CreditSummary(BaseModel):
    available: int = Field(ge=0)
    reserved: int = Field(ge=0)
    recent: list[CreditEntry] = Field(max_length=20)


# 006 campaign engine (specs/006-campaign-engine/contracts/openapi.campaign.yaml) --------------

ChipId = Literal[
    "ini_bagus",
    "terlalu_ai",
    "warna_norak",
    "produknya_beda",
    "kurang_lokal",
    "terlalu_ramai",
    "teks_tidak_natural",
]
RegistrationKind = Literal["PIRT", "BPOM_MD", "BPOM_ML", "BPOM_NA"]


class CampaignBriefDraft(CampaignBrief):
    """CampaignBrief v1 for estimate and pre-check: partial briefs are accepted (only goal,
    channels and languages are required)."""

    schemaVersion: Literal[1] = 1
    productSkuClusterId: str | None = Field(default=None, pattern=r"^sku-[0-9A-Za-z]{10,40}$")


class OptionItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    labelKey: str


class ChannelOption(OptionItem):
    ratio: str
    generationMode: Literal["generate", "cutout_on_white", "real_photo_only"]


class ProductOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skuClusterId: str
    name: str
    coverAssetId: str
    cutoutReady: bool
    halalDisplayAllowed: bool
    registrations: list[RegistrationKind]
    notReadyReason: Literal["cutout_missing", "cutout_failed", "quality_poor"] | None = None


class PresetOption(BaseModel):
    model_config = ConfigDict(extra="forbid")

    presetId: str
    labelKey: str
    isDefault: bool
    previewAssetId: str | None = None


class BriefFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    visible: list[str]
    required: list[str]


class CampaignOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fields: BriefFields
    goals: list[OptionItem]
    occasions: list[OptionItem]
    promoTypes: list[OptionItem]
    channels: list[ChannelOption]
    products: list[ProductOption]
    presets: list[PresetOption]
    chips: list[OptionItem]
    nDefault: Literal[1, 2, 4]
    loopCap: int = Field(ge=1, le=2)
    languages: list[Locale]
    brandReady: bool


class CampaignEstimate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    n: Literal[1, 2, 4]
    nReason: Literal["default", "rate_budget", "credits", "engine_capability"]
    loopCap: int = Field(ge=1, le=2)
    skipsGeneration: bool = Field(
        description="True when every selected channel is cutout_on_white or real_photo_only"
    )
    estimates: list[CostEstimateOut] = Field(description="005 CostEstimate per offered engine")


class PrecheckResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    findings: list[PrecheckFinding]
    canStart: bool = Field(description="False when a BLOCKER finding refuses the start")
    confirmRequired: list[str] = Field(description="MAJOR rule ids the user must confirm")


class CandidateSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidateId: str
    index: int
    loop: int
    stage: Literal["draft", "refine", "final"]
    status: Literal["ready", "blocked", "discarded", "picked", "best", "final"]
    presetId: str
    composited: bool
    verdicts: list[dict] | None = Field(default=None, description="GuardianVerdict v1")
    chips: list[str] | None = None


class CampaignProfileView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    loopCap: int | None = None
    n: int | None = None
    draftQuality: str | None = None
    finalQuality: str | None = None
    pickTimeoutS: int | None = None


class PickView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    state: Literal["none", "awaiting", "received", "auto", "skipped"] = "none"
    candidateId: str | None = None
    expiresAt: str | None = None


class CampaignRunDetail(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True, serialize_by_alias=True)

    runId: str
    kind: Literal["campaign", "campaign_replay"]
    brief: dict = Field(description="CampaignBrief v1")
    profile: CampaignProfileView
    candidates: list[CandidateSummary]
    pick: PickView
    copy_: dict | None = Field(
        default=None,
        alias="copy",
        description="CopyPack (copyId, languages, register, disclaimers, flags, rewrites)",
    )
    result: dict | None = Field(default=None, description="campaign-result v1")
    eventsAvailable: bool
    replayOf: str | None = None


class ChipItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidateId: str = Field(pattern=CANDIDATE_ID_PATTERN)
    chip: ChipId


class PickRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidateId: str = Field(pattern=CANDIDATE_ID_PATTERN)
    chips: list[ChipItem] | None = Field(default=None, max_length=28)


class ChipsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chips: list[ChipItem] = Field(min_length=1, max_length=28)


class PinRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    runId: str = Field(pattern=RUN_ID_PATTERN)
    label: str | None = Field(default=None, max_length=80)


class Replay(BaseModel):
    model_config = ConfigDict(extra="forbid")

    replayId: str
    sourceRunId: str
    label: str
    pinnedAt: str
    durationS: int = Field(ge=1, le=90)


class ReplayList(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[Replay]
    limit: Literal[5] = 5
