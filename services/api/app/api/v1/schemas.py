"""Response and request schemas for /api/v1 (contracts/openapi.yaml)."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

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
