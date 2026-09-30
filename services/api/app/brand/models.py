"""Brand slice models (data-model.md, contracts/brand/*, contracts/openapi.brand.yaml).

Stored documents live in Cosmos `jr/brands` (HPK `/tenantId`, `/id`). The profile and rubric are
kept as JSON objects validated against the frozen JSON schemas (`schemas.py`), which are the single
source of truth for their shape; the pydantic models below type the envelopes, requests and views.
`tenantId` is stored but never returned: every view is built by `to_view()` style helpers.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

BrandStatusName = Literal["none", "draft_only", "active"]
Category = Literal[
    "makanan_olahan",
    "minuman",
    "katering",
    "kosmetik",
    "fashion_batik",
    "kerajinan",
    "rumah_tangga",
    "lainnya",
]
Channel = Literal[
    "shopee", "tokopedia_tiktokshop", "instagram", "whatsapp", "facebook", "food_delivery"
]
HalalAnswer = Literal["sudah_halal", "sedang_proses", "belum", "tidak_perlu", "unknown"]
RegistrationAnswer = Literal["pirt", "bpom", "none", "unknown"]
Section = Literal[
    "logo", "palette", "typography", "tone", "photography", "presets", "do_dont", "rubric"
]
EditableSection = Literal[
    "logo", "palette", "typography", "tone", "photography", "presets", "do_dont"
]
Provenance = Literal["generated", "seller", "kept_from_active"]
OriginKind = Literal["generated", "edited", "rollback", "seed"]
RegistrationType = Literal["PIRT", "BPOM_MD", "BPOM_ML", "BPOM_NA"]
Issuer = Literal["BPJPH", "MUI_legacy"]

ASSET_ID = r"^la-[0-9A-Za-z]{10,40}$"
SKU_ID = r"^sku-[0-9A-Za-z]{10,40}$"
BRAND_ID = r"^b-[0-9A-Za-z]{10,40}$"
DRAFT_ID = r"^bkd-[0-9A-Za-z]{10,40}$"
HEX = r"^#[0-9A-Fa-f]{6}$"


class _Doc(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


# Shared value objects ------------------------------------------------------------------------


class BlobRef(_Doc):
    container: str = Field(max_length=63)
    blob: str = Field(max_length=512)


class LutRecipe(_Strict):
    base: Literal["warm_natural", "neutral_muted", "warm_lifted", "minimal", "brand_paper"]
    temperatureK: int = Field(ge=-800, le=800)
    tint: int = Field(ge=-20, le=20)
    saturation: float = Field(ge=0.7, le=1.1)
    contrast: float = Field(ge=0.85, le=1.15)
    blackLift: float = Field(ge=0, le=0.08)
    grainSigma: float = Field(ge=0, le=4)
    vignettePct: float = Field(ge=0, le=15)
    sharpenPercent: int = Field(ge=0, le=80)
    paperColorKey: str | None = Field(default=None, pattern=r"^[a-z][a-z0-9_]{1,40}$")


class RulesPackRef(_Strict):
    packId: str = Field(pattern=r"^[a-z]+/[a-z0-9-]+$")
    version: int = Field(ge=1)
    scope: Literal["global", "category", "channel", "brand"]
    reason: str = Field(max_length=120)
    resolved: bool = False


class Warning_(_Doc):
    code: str = Field(pattern=r"^[a-z]+\.[a-z_]+$")
    section: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)


class SectionState(_Doc):
    provenance: Provenance = "generated"
    changedFromActive: bool = False
    status: Literal["pending", "ready", "warning"] = "ready"


class KitFiles(_Doc):
    logo: dict[str, BlobRef] = Field(default_factory=dict)
    swatches: BlobRef | None = None
    previews: dict[str, BlobRef] = Field(default_factory=dict)
    brandbookId: BlobRef | None = None
    brandbookEn: BlobRef | None = None


class ModelUse(_Doc):
    deployment: Literal["chat", "chat-fallback"] = "chat"
    model: str = "gpt-6-luna"
    effort: Literal["high", "xhigh"] = "xhigh"
    fallbackUsed: bool = False


class KitMeta(_Doc):
    templateId: str = "umkm-default"
    templateVersion: int = 1
    catalogVersions: dict[str, int] = Field(default_factory=dict)
    paletteAlgo: str = "kmeans8-lab-de10-v1"
    models: dict[str, ModelUse] = Field(default_factory=dict)


class Origin(_Doc):
    kind: OriginKind
    sourceRunId: str | None = None
    sourceDraftId: str | None = None
    basedOnVersion: int | None = None
    rollbackOf: int | None = None


# Stored documents ----------------------------------------------------------------------------


class KitRunStamp(_Doc):
    at: str
    runId: str | None = None


class Brand(_Doc):
    """`type: brand`, one per tenant."""

    id: str = Field(pattern=BRAND_ID)
    tenantId: str
    type: Literal["brand"] = "brand"
    name: str = Field(min_length=1, max_length=80)
    source: Literal["auto_brand_kit"] = "auto_brand_kit"
    activeVersion: int | None = None
    latestVersion: int = 0
    draftId: str | None = None
    activeKitRunId: str | None = None
    kitRunsWindow: list[KitRunStamp] = Field(default_factory=list)
    autoStart: Literal["pending", "done", "skipped"] = "pending"
    regulatedRevision: int = 0
    createdAt: str
    updatedAt: str

    @property
    def status(self) -> BrandStatusName:
        if self.activeVersion is not None:
            return "active"
        return "draft_only" if self.draftId else "none"

    def to_doc(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


class BrandKitDraft(_Doc):
    """`type: brand_kit_draft`."""

    id: str = Field(pattern=DRAFT_ID)
    tenantId: str
    type: Literal["brand_kit_draft"] = "brand_kit_draft"
    brandId: str
    profile: dict[str, Any]
    rubric: dict[str, Any]
    rulesPacks: list[dict[str, Any]]
    fontPairings: list[dict[str, Any]] = Field(default_factory=list)
    selectedPairing: int = Field(default=0, ge=0, le=2)
    sectionState: dict[str, SectionState] = Field(default_factory=dict)
    warnings: list[Warning_] = Field(default_factory=list)
    runId: str | None = None
    basedOnVersion: int | None = None
    files: KitFiles = Field(default_factory=KitFiles)
    meta: KitMeta = Field(default_factory=KitMeta)
    createdBy: str
    createdAt: str
    updatedAt: str

    def to_doc(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


class BrandKitVersion(_Doc):
    """`type: brand_kit_version`, immutable (brand-kit-version.v1)."""

    schemaVersion: Literal[1] = 1
    id: str
    type: Literal["brand_kit_version"] = "brand_kit_version"
    tenantId: str
    brandId: str
    version: int = Field(ge=1)
    source: Literal["auto_brand_kit"] = "auto_brand_kit"
    profile: dict[str, Any]
    rubric: dict[str, Any]
    rulesPacks: list[dict[str, Any]]
    origin: Origin
    confirmedBy: str
    confirmedAt: str
    files: dict[str, Any]
    meta: KitMeta

    @staticmethod
    def doc_id(brand_id: str, version: int) -> str:
        return f"bkv-{brand_id}-{version}"

    def to_doc(self) -> dict[str, Any]:
        return self.model_dump(mode="json")

    def to_view(self) -> dict[str, Any]:
        """brand-kit-version.v1 content without `tenantId` and `files` (T010)."""
        return self.model_dump(mode="json", exclude={"tenantId", "files", "type", "id"})


class HalalCertificate(_Doc):
    certId: str
    number: str = Field(max_length=40)
    issuer: Issuer
    issuedAt: str | None = None
    expiresAt: str
    skuClusterIds: list[str] = Field(min_length=1, max_length=100)
    photoAssetId: str | None = None
    verified: Literal[False] = False


class Registration(_Doc):
    skuClusterId: str
    type: RegistrationType
    number: str = Field(max_length=40)
    verified: Literal[False] = False


class BrandRegulated(_Doc):
    """`type: brand_regulated`, `id: reg-<brandId>`."""

    id: str
    tenantId: str
    type: Literal["brand_regulated"] = "brand_regulated"
    brandId: str
    revision: int = 0
    halalCertificates: list[HalalCertificate] = Field(default_factory=list, max_length=20)
    registrations: list[Registration] = Field(default_factory=list, max_length=100)
    attestedBy: str | None = None
    attestedAt: str | None = None
    updatedAt: str | None = None

    def to_doc(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


# Requests ------------------------------------------------------------------------------------


class KitAnswers(_Strict):
    category: Category | None = None
    targetBuyer: str | None = Field(default=None, max_length=120)
    toneWords: list[str] | None = Field(default=None, max_length=3)
    halal: HalalAnswer | None = None
    registration: RegistrationAnswer | None = None
    channels: list[Channel] | None = None

    @field_validator("toneWords")
    @classmethod
    def _tone_words(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        if any(len(w) > 24 for w in value):
            raise ValueError("tone words are at most 24 characters")
        return [w.strip() for w in value if w.strip()]

    @field_validator("channels")
    @classmethod
    def _unique(cls, value: list[str] | None) -> list[str] | None:
        if value is not None and len(set(value)) != len(value):
            raise ValueError("channels must be unique")
        return value


class BrandKitRunInput(_Strict):
    """Public input of `POST /api/v1/runs` with `kind: brand_kit` (openapi.brand.yaml)."""

    logoAssetId: str | None = Field(default=None, pattern=ASSET_ID)
    noLogo: bool
    productAssetIds: list[str] = Field(min_length=3, max_length=10)
    businessName: str | None = Field(default=None, max_length=80)
    answers: KitAnswers | None = None
    replaceDraft: bool = False

    @field_validator("productAssetIds")
    @classmethod
    def _products(cls, value: list[str]) -> list[str]:
        import re

        if len(set(value)) != len(value):
            raise ValueError("productAssetIds must be unique")
        if not all(re.match(ASSET_ID, v) for v in value):
            raise ValueError("invalid asset id")
        return value


class BrandKitRunData(BrandKitRunInput):
    """Stored run input: the public input plus how the run was started (data-model Kit Run)."""

    reason: Literal["manual", "autostart", "seed"] = "manual"


class PaletteAssign(_Strict):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]{1,40}$")
    role: Literal["primary", "secondary", "accent", "neutral"]
    candidateIndex: int | None = Field(default=None, ge=0, le=7)
    customHex: str | None = Field(default=None, pattern=HEX)
    nameId: str | None = Field(default=None, max_length=40)


class PalettePatch(_Strict):
    assign: list[PaletteAssign] = Field(default_factory=list, max_length=8)


class TaglinePatch(_Strict):
    id: str = Field(min_length=1, max_length=60)


class TonePatch(_Strict):
    register_: Literal["santai_umkm", "formal_baku", "gaul_muda"] | None = Field(
        default=None, alias="register"
    )
    sapaan: Literal["kak", "kamu", "Anda"] | None = None
    emojiMax: int | None = Field(default=None, ge=0, le=3)
    principles: list[str] | None = Field(default=None, min_length=3, max_length=3)
    voiceSamples: list[str] | None = Field(default=None, max_length=10)

    @field_validator("principles")
    @classmethod
    def _principles(cls, value: list[str] | None) -> list[str] | None:
        if value is not None and any(not p.strip() or len(p) > 40 for p in value):
            raise ValueError("principles are 1 to 40 characters")
        return value

    @field_validator("voiceSamples")
    @classmethod
    def _voice(cls, value: list[str] | None) -> list[str] | None:
        if value is not None and any(len(v) > 600 for v in value):
            raise ValueError("voice samples are at most 600 characters")
        return value


class PresetsPatch(_Strict):
    selected: list[str] | None = Field(default=None, min_length=4, max_length=6)
    defaultPresetId: str | None = None


class KitDraftPatch(_Strict):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    tagline: TaglinePatch | None = None
    palette: PalettePatch | None = None
    fontPairingIndex: int | None = Field(default=None, ge=0, le=2)
    tone: TonePatch | None = None
    presets: PresetsPatch | None = None
    do: list[str] | None = Field(default=None, min_length=5, max_length=5)
    dont: list[str] | None = Field(default=None, min_length=5, max_length=5)
    customBannedTerms: list[str] | None = Field(default=None, max_length=50)
    keepFromActive: list[EditableSection] | None = None

    @field_validator("do", "dont")
    @classmethod
    def _lines(cls, value: list[str] | None) -> list[str] | None:
        if value is not None and any(not v.strip() or len(v) > 120 for v in value):
            raise ValueError("items are 1 to 120 characters")
        return value

    @field_validator("customBannedTerms")
    @classmethod
    def _terms(cls, value: list[str] | None) -> list[str] | None:
        if value is not None and any(not v.strip() or len(v) > 80 for v in value):
            raise ValueError("terms are 1 to 80 characters")
        return value


class HalalCertificateIn(_Strict):
    certId: str | None = Field(default=None, pattern=r"^hc-[0-9A-Za-z]{10,40}$")
    number: str = Field(min_length=1, max_length=40)
    issuer: Issuer
    issuedAt: str | None = None
    expiresAt: str
    skuClusterIds: list[str] = Field(min_length=1, max_length=100)
    photoAssetId: str | None = Field(default=None, pattern=ASSET_ID)
    status: str | None = Field(default=None, description="Read only; ignored on write")


class RegistrationIn(_Strict):
    skuClusterId: str = Field(pattern=SKU_ID)
    type: RegistrationType
    number: str = Field(min_length=1, max_length=40)


class RegulatedProfilePut(_Strict):
    halalCertificates: list[HalalCertificateIn] = Field(max_length=20)
    registrations: list[RegistrationIn] = Field(max_length=100)
    attestation: bool


# Views ---------------------------------------------------------------------------------------


class ReadLink(BaseModel):
    url: str
    expiresAt: str


class DraftSummary(BaseModel):
    draftId: str
    basedOnVersion: int | None = None
    warningCount: int = 0
    runId: str | None = None


class Reminder(BaseModel):
    certId: str
    expiresAt: str
    status: Literal["expiring", "expired"]


class BrandStatus(BaseModel):
    brandId: str | None
    name: str
    status: BrandStatusName
    activeVersion: int | None
    latestVersion: int
    draft: DraftSummary | None
    activeKitRunId: str | None
    kitRunsRemaining24h: int = Field(ge=0)
    kitRunsResetAt: str | None = None
    regulatedRevision: int
    regulatedReminders: list[Reminder] = Field(default_factory=list)
    autoKitEnabled: bool


class CatalogItem(BaseModel):
    id: str
    labelKey: str


class PresetItem(CatalogItem):
    descriptionKey: str
    categories: list[str] = Field(default_factory=list)


class RegisterItem(CatalogItem):
    sapaan: list[str]
    emojiMax: int


class FontItem(BaseModel):
    family: str
    weights: list[int]
    classification: str


class BrandCatalogView(BaseModel):
    version: int
    categories: list[CatalogItem]
    channels: list[CatalogItem]
    fonts: list[FontItem]
    presets: list[PresetItem]
    registers: list[RegisterItem]
    halalAnswers: list[CatalogItem]
    registrationAnswers: list[CatalogItem]


class CandidateLogo(BaseModel):
    assetId: str
    thumbUrl: str | None = None


class CandidateProduct(BaseModel):
    assetId: str
    skuClusterId: str | None = None
    productName: str | None = None
    thumbUrl: str | None = None
    qualityScore: int | None = None


class Candidates(BaseModel):
    logos: list[CandidateLogo] = Field(default_factory=list)
    products: list[CandidateProduct] = Field(default_factory=list)


class KitSuggestions(BaseModel):
    logoAssetId: str | None
    productAssetIds: list[str]
    answers: KitAnswers
    eligibleProductCount: int
    minProducts: int
    maxProducts: int
    canStart: bool
    blockedReason: Literal["not_enough_products", "run_active", "cap_reached"] | None = None
    activeKitRunId: str | None = None
    draftExists: bool = False
    businessName: str = ""
    candidates: Candidates = Field(default_factory=Candidates)


class Blocker(BaseModel):
    code: str
    section: str
    term: str


class KitDraftView(BaseModel):
    draftId: str
    brandId: str
    etag: str
    basedOnVersion: int | None
    runId: str | None = None
    profile: dict[str, Any]
    rubric: dict[str, Any]
    rulesPacks: list[dict[str, Any]]
    fontPairings: list[dict[str, Any]]
    selectedPairing: int = 0
    sections: dict[str, SectionState]
    warnings: list[Warning_]
    blockers: list[Blocker] = Field(default_factory=list)
    links: dict[str, ReadLink] = Field(default_factory=dict)


class OriginView(BaseModel):
    kind: OriginKind
    rollbackOf: int | None = None
    basedOnVersion: int | None = None


class KitVersionSummary(BaseModel):
    version: int
    active: bool
    origin: OriginView
    confirmedBy: str
    confirmedByName: str | None = None
    confirmedAt: str
    paletteHex: list[str] = Field(default_factory=list)


class KitVersionList(BaseModel):
    items: list[KitVersionSummary]


class KitVersionView(BaseModel):
    version: int
    active: bool
    kit: dict[str, Any]
    links: dict[str, ReadLink] = Field(default_factory=dict)


class HalalStatus(BaseModel):
    status: Literal["valid", "expiring", "expired", "none"]
    certNumber: str | None = None
    issuer: Issuer | None = None
    expiresAt: str | None = None


class RegistrationView(BaseModel):
    type: RegistrationType
    number: str


class ProductRegulated(BaseModel):
    skuClusterId: str
    name: str | None = None
    halal: HalalStatus
    registrations: list[RegistrationView] = Field(default_factory=list)


class HalalCertificateView(BaseModel):
    certId: str
    number: str
    issuer: Issuer
    issuedAt: str | None = None
    expiresAt: str
    skuClusterIds: list[str]
    photoAssetId: str | None = None
    status: Literal["valid", "expiring", "expired"]


class RegistrationOut(BaseModel):
    skuClusterId: str
    type: RegistrationType
    number: str


class RegulatedWarning(BaseModel):
    code: str
    path: str


class RegulatedProfileView(BaseModel):
    etag: str
    revision: int
    verified: Literal[False] = False
    halalCertificates: list[HalalCertificateView]
    registrations: list[RegistrationOut]
    products: list[ProductRegulated]
    attestedBy: str | None = None
    attestedAt: str | None = None
    warnings: list[RegulatedWarning] = Field(default_factory=list)
