"""Smart Asset Library models (feature 003).

`LibraryAsset` mirrors the frozen record `contracts/library/library-asset.v1.schema.json` exactly
(field names are the stored camelCase names). API views (`LibraryAssetView`, summaries, requests)
follow `specs/003-smart-asset-library/contracts/openapi.library.yaml`. `tenantId`, file references
and internal markers never leave the api: `to_view()` drops them.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

Category = Literal[
    "product",
    "packaging",
    "logo",
    "store_front",
    "store_interior",
    "staff",
    "owner",
    "prop",
    "background",
    "lifestyle",
    "menu",
    "other",
]
CATEGORIES: tuple[str, ...] = Category.__args__  # type: ignore[attr-defined]

AssetStatus = Literal[
    "uploaded",
    "processing",
    "ready",
    "needs_review",
    "duplicate",
    "quarantined",
    "failed",
    "deleted",
]
TerminalIngestStatus = Literal["ready", "needs_review", "duplicate", "quarantined", "failed"]
Slot = Literal["photo", "logo"]
QualityBand = Literal["good", "fair", "poor"]
ConsentStatus = Literal["not_applicable", "unknown", "granted", "declined"]
CutoutStatus = Literal["none", "ready", "needs_review", "failed"]
CutoutReason = Literal[
    "fg_too_small", "fg_too_large", "multiple_objects", "touches_edge", "holes", "segmenter_error"
]
SafetyStatus = Literal["pending", "pass", "needs_review", "quarantined"]
SafetyCategory = Literal["Hate", "SelfHarm", "Sexual", "Violence"]
EmbeddingImageState = Literal["none", "ok", "pending", "failed"]
EmbeddingTextState = Literal["none", "ok", "failed"]
LineageSource = Literal["upload", "retake", "seed"]
UserEditable = Literal["category", "productName", "variant", "tags", "skuClusterId"]
IndexState = Literal["none", "current", "stale"]
PurgeState = Literal["none", "pending", "done"]
Mime = Literal["image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"]
FramingIssue = Literal[
    "cut_off", "too_small", "cluttered", "tilted", "glare", "obstructed", "text_unreadable"
]
RETAKE_TIP_IDS: tuple[str, ...] = (
    "RT-BLUR",
    "RT-DARK",
    "RT-BRIGHT",
    "RT-BACKLIT",
    "RT-LOWRES",
    "RT-CUTOFF",
    "RT-SMALL",
    "RT-CLUTTER",
    "RT-TILT",
    "RT-GLARE",
    "RT-TEXT",
)
ACCEPTED_MIMES: tuple[str, ...] = Mime.__args__  # type: ignore[attr-defined]

ASSET_ID = r"^la-[0-9A-Za-z]{10,40}$"
SKU_ID = r"^sku-[0-9A-Za-z]{10,40}$"
BATCH_ID = r"^lb-[0-9A-Za-z]{10,40}$"
RUN_ID = r"^r-[0-9A-Za-z]{10,40}$"
SHA256 = r"^[0-9a-f]{64}$"


class _Record(BaseModel):
    """Stored sub-objects: unknown fields are ignored on read, never written."""

    model_config = ConfigDict(extra="ignore", populate_by_name=True)


# LibraryAsset v1 -----------------------------------------------------------------------------


class FileRef(_Record):
    container: str
    blob: str = Field(max_length=512)
    mime: Mime
    bytes: int | None = Field(default=None, ge=0)
    width: int | None = Field(default=None, ge=1)
    height: int | None = Field(default=None, ge=1)


class Description(_Record):
    captionId: str = Field(default="", max_length=600)
    captionEn: str = Field(default="", max_length=600)
    scene: str | None = Field(default=None, max_length=120)
    props: list[str] = Field(default_factory=list, max_length=12)
    tags: list[str] = Field(default_factory=list, max_length=20)
    hasText: bool = False
    ocrText: str | None = Field(default=None, max_length=1000)


class DominantColor(_Record):
    hex: str = Field(pattern=r"^#[0-9A-F]{6}$")
    ratio: float = Field(ge=0, le=1)


class Quality(_Record):
    score: int = Field(ge=0, le=100)
    band: QualityBand
    blur: int = Field(ge=0, le=100)
    exposure: int = Field(ge=0, le=100)
    resolution: int = Field(ge=0, le=100)
    framing: int = Field(ge=0, le=100)
    retakeTipIds: list[str] = Field(default_factory=list, max_length=3)


class Fingerprint(_Record):
    sha256: str = Field(pattern=SHA256)
    phash: str | None = Field(default=None, pattern=r"^[0-9a-f]{16}$")
    width: int | None = Field(default=None, ge=1)
    height: int | None = Field(default=None, ge=1)


class Duplicate(_Record):
    groupId: str | None = Field(default=None, max_length=64)
    isPrimary: bool = True
    primaryId: str | None = None
    notDuplicateOf: list[str] = Field(default_factory=list, max_length=50)


class People(_Record):
    count: int = Field(default=0, ge=0)
    consent: ConsentStatus = "not_applicable"
    consentBy: str | None = Field(default=None, max_length=80)
    consentAt: str | None = None


class Cutout(_Record):
    status: CutoutStatus = "none"
    reasons: list[CutoutReason] = Field(default_factory=list, max_length=5)
    foregroundRatio: float | None = Field(default=None, ge=0, le=1)
    bbox: list[float] | None = Field(default=None, min_length=4, max_length=4)
    file: FileRef | None = None
    segmenter: str | None = Field(default=None, max_length=64)


class Safety(_Record):
    status: SafetyStatus = "pending"
    maxSeverity: int | None = Field(default=None, ge=0, le=7)
    categories: list[SafetyCategory] = Field(default_factory=list, max_length=4)
    confirmedBy: str | None = Field(default=None, max_length=80)


class Files(_Record):
    original: FileRef | None = None
    working: FileRef | None = None
    thumb: FileRef | None = None


class Embeddings(_Record):
    image: EmbeddingImageState = "none"
    imageModel: str | None = Field(default=None, max_length=64)
    imageRetries: int = Field(default=0, ge=0, le=10)
    text: EmbeddingTextState = "none"
    textModel: str | None = Field(default=None, max_length=64)


class Lineage(_Record):
    batchId: str = Field(pattern=BATCH_ID)
    runIds: list[str] = Field(default_factory=list, max_length=20)
    uploadedBy: str = Field(max_length=80)
    source: LineageSource = "upload"
    retakeOf: str | None = None
    fileName: str = Field(max_length=255)
    uploadedAt: str


class Models(_Record):
    verbalizerDeployment: str | None = None
    verbalizerModel: str | None = None
    verbalizerEffort: Literal["low", "medium", "high", "xhigh"] | None = None
    embedModel: str | None = None
    visionModelVersion: str | None = None
    safetyApiVersion: str | None = None
    segmenter: str | None = None


class Failure(_Record):
    code: str = Field(max_length=64)
    step: str = Field(max_length=64)
    at: str


class LibraryAsset(_Record):
    """Stored record (`assets`, HPK `/tenantId,/id`, `type: library_asset`)."""

    schemaVersion: Literal[1] = 1
    id: str = Field(pattern=ASSET_ID)
    tenantId: str = Field(pattern=r"^t-[a-z0-9-]{3,60}$")
    type: Literal["library_asset"] = "library_asset"
    brandId: str | None = None
    status: AssetStatus = "uploaded"
    slot: Slot = "photo"
    category: Category = "other"
    categoryConfidence: float | None = Field(default=None, ge=0, le=1)
    skuClusterId: str | None = None
    productName: str | None = Field(default=None, max_length=80)
    variant: str | None = Field(default=None, max_length=80)
    description: Description | None = None
    dominantColors: list[DominantColor] = Field(default_factory=list, max_length=5)
    quality: Quality | None = None
    fingerprint: Fingerprint
    duplicate: Duplicate = Field(default_factory=Duplicate)
    people: People = Field(default_factory=People)
    cutout: Cutout = Field(default_factory=Cutout)
    safety: Safety = Field(default_factory=Safety)
    files: Files = Field(default_factory=Files)
    embeddings: Embeddings = Field(default_factory=Embeddings)
    lineage: Lineage
    userEdited: list[UserEditable] = Field(default_factory=list)
    models: Models | None = None
    indexState: IndexState = "none"
    purgeState: PurgeState = "none"
    failure: Failure | None = None
    createdAt: str
    updatedAt: str
    processedAt: str | None = None
    deletedAt: str | None = None
    deletedBy: str | None = None

    def to_doc(self) -> dict[str, Any]:
        """Stored JSON; optional sections that are unset are omitted (the schema allows it)."""
        omit = {
            name for name in ("description", "quality", "models") if getattr(self, name) is None
        }
        return self.model_dump(mode="json", exclude=omit)

    @property
    def usable(self) -> bool:
        return self.status in ("ready", "needs_review") and self.duplicate.isPrimary

    @property
    def cluster_member(self) -> bool:
        """Counts toward a product's memberCount and cover (service and pipeline share this)."""
        return self.duplicate.isPrimary and self.status in ("ready", "needs_review")

    @property
    def composition_eligible(self) -> bool:
        """FR-042 / data-model: ready, primary, safety pass, consent not blocking."""
        return (
            self.status == "ready"
            and self.duplicate.isPrimary
            and self.safety.status == "pass"
            and self.people.consent in ("not_applicable", "granted")
        )

    def to_view(
        self, *, etag: str, links: ReadLinks | None = None, can_edit: bool = True
    ) -> LibraryAssetView:
        return LibraryAssetView(
            id=self.id,
            etag=etag,
            status=self.status,
            slot=self.slot,
            category=self.category,
            categoryConfidence=self.categoryConfidence,
            skuClusterId=self.skuClusterId,
            productName=self.productName,
            variant=self.variant,
            description=self.description.model_dump(mode="json") if self.description else None,
            dominantColors=[c.model_dump(mode="json") for c in self.dominantColors],
            quality=self.quality.model_dump(mode="json") if self.quality else None,
            people=self.people.model_dump(mode="json"),
            cutout=self.cutout.model_dump(mode="json", exclude={"file"}),
            safety=self.safety.model_dump(mode="json"),
            duplicate=self.duplicate.model_dump(mode="json"),
            lineage=self.lineage.model_dump(mode="json"),
            userEdited=list(self.userEdited),
            links=links,
            canEdit=can_edit,
            failure=self.failure.model_dump(mode="json") if self.failure else None,
            createdAt=self.createdAt,
            updatedAt=self.updatedAt,
            processedAt=self.processedAt,
        )


# Other stored documents ----------------------------------------------------------------------


class SkuClusterDoc(_Record):
    """Stored product cluster (`assets`, `type: sku_cluster`)."""

    id: str = Field(pattern=SKU_ID)
    tenantId: str
    type: Literal["sku_cluster"] = "sku_cluster"
    name: str = Field(min_length=1, max_length=80)
    variants: list[str] = Field(default_factory=list)
    coverAssetId: str | None = None
    memberCount: int = Field(default=0, ge=0)
    source: Literal["ai", "user"] = "ai"
    userEdited: list[Literal["name", "coverAssetId"]] = Field(default_factory=list)
    mergedInto: str | None = None
    createdAt: str
    updatedAt: str

    def to_doc(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


class BatchItem(_Record):
    assetId: str
    clientId: str = Field(max_length=64)
    fileName: str = Field(max_length=255)
    declaredSha256: str = Field(pattern=SHA256)
    declaredBytes: int = Field(ge=1)
    mime: Mime
    slot: Slot = "photo"
    received: bool = False


class LibraryBatch(_Record):
    """Stored upload batch (`assets`, `type: library_batch`)."""

    id: str = Field(pattern=BATCH_ID)
    tenantId: str
    type: Literal["library_batch"] = "library_batch"
    createdBy: str
    state: Literal["open", "committed", "expired"] = "open"
    retakeOf: str | None = None
    items: list[BatchItem] = Field(default_factory=list)
    runId: str | None = None
    expiresAt: str
    createdAt: str

    def to_doc(self) -> dict[str, Any]:
        return self.model_dump(mode="json")


# Run kind input ------------------------------------------------------------------------------


class LibraryIngestInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    batchId: str = Field(pattern=BATCH_ID)
    assetIds: list[str] = Field(min_length=1, max_length=30)
    reason: Literal["upload", "reingest", "seed"] = "upload"


class IngestUsage(BaseModel):
    """Recorded on the run result and in telemetry (FR-008)."""

    verbalizerCalls: int = 0
    fallbackCalls: int = 0
    inputTokens: int = 0
    outputTokens: int = 0
    reasoningTokens: int = 0
    embedCalls: int = 0
    visionCalls: int = 0
    safetyCalls: int = 0
    segmentations: int = 0

    def add(self, other: IngestUsage) -> None:
        for name in type(self).model_fields:
            setattr(self, name, getattr(self, name) + getattr(other, name))


# API views and requests (openapi.library.yaml) -----------------------------------------------


class ReadLinks(BaseModel):
    thumb: str | None = None
    working: str | None = None
    original: str | None = None
    cutout: str | None = None
    expiresAt: str | None = None


class LibraryAssetView(BaseModel):
    """LibraryAsset v1 minus tenantId, files and internal markers, plus links, etag, canEdit."""

    id: str
    etag: str
    status: str
    slot: str
    category: Category
    categoryConfidence: float | None = None
    skuClusterId: str | None = None
    productName: str | None = None
    variant: str | None = None
    description: dict[str, Any] | None = None
    dominantColors: list[dict[str, Any]] = Field(default_factory=list)
    quality: dict[str, Any] | None = None
    people: dict[str, Any]
    cutout: dict[str, Any]
    safety: dict[str, Any]
    duplicate: dict[str, Any]
    lineage: dict[str, Any]
    userEdited: list[str]
    links: ReadLinks | None = None
    canEdit: bool
    failure: dict[str, Any] | None = None
    createdAt: str
    updatedAt: str
    processedAt: str | None = None


class LibraryAssetSummary(BaseModel):
    id: str
    status: str
    category: Category
    productName: str | None = None
    variant: str | None = None
    skuClusterId: str | None = None
    qualityBand: QualityBand | None = None
    topTipId: str | None = None
    peopleCount: int = 0
    consent: str = "not_applicable"
    cutoutStatus: str = "none"
    duplicateCount: int = 0
    thumb: str | None = None
    score: float | None = None
    updatedAt: str

    @classmethod
    def of(
        cls,
        asset: LibraryAsset,
        *,
        thumb: str | None = None,
        duplicate_count: int = 0,
        score: float | None = None,
    ) -> LibraryAssetSummary:
        quality = asset.quality
        return cls(
            id=asset.id,
            status=asset.status,
            category=asset.category,
            productName=asset.productName,
            variant=asset.variant,
            skuClusterId=asset.skuClusterId,
            qualityBand=quality.band if quality else None,
            topTipId=quality.retakeTipIds[0] if quality and quality.retakeTipIds else None,
            peopleCount=asset.people.count,
            consent=asset.people.consent,
            cutoutStatus=asset.cutout.status,
            duplicateCount=duplicate_count,
            thumb=thumb,
            score=score,
            updatedAt=asset.updatedAt,
        )


class AssetGroup(BaseModel):
    key: str
    label: str
    count: int


class AssetPage(BaseModel):
    items: list[LibraryAssetSummary]
    groups: list[AssetGroup] | None = None
    nextCursor: str | None = None
    linksExpireAt: str | None = None


class CreateBatchFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    clientId: str = Field(max_length=64)
    fileName: str = Field(max_length=255)
    mime: str = Field(max_length=64, description="Checked against the accepted list (415)")
    bytes: int = Field(ge=1)
    sha256: str = Field(pattern=SHA256)
    slot: Slot


class CreateBatchRequest(BaseModel):
    """Tenant never appears here; size, type and count limits return library error codes."""

    model_config = ConfigDict(extra="forbid")

    retakeOf: str | None = Field(default=None, pattern=ASSET_ID, description="Only with one file")
    files: list[CreateBatchFile] = Field(min_length=1)


class BatchItemResult(BaseModel):
    clientId: str
    action: Literal["upload", "exists", "rejected"]
    assetId: str | None = None
    existingAssetId: str | None = None
    reasonCode: str | None = None


class BatchView(BaseModel):
    batchId: str
    expiresAt: str
    items: list[BatchItemResult]


class IngestAccepted(BaseModel):
    runId: str
    batchId: str
    assetIds: list[str]


class UpdateAssetRequest(BaseModel):
    """Only fields present in the body are applied (`model_fields_set`)."""

    model_config = ConfigDict(extra="forbid")

    category: Category | None = None
    productName: str | None = Field(default=None, max_length=80)
    variant: str | None = Field(default=None, max_length=80)
    tags: list[str] | None = Field(default=None, max_length=20)
    skuClusterId: str | None = Field(
        default=None, description="Existing product id, or null to detach"
    )


class ConsentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consent: Literal["granted", "declined"]
    attestation: Literal["library.consent.attest.v1"]


class DuplicateOverrideRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["not_duplicate", "make_primary"]


class DuplicateGroup(BaseModel):
    groupId: str | None = None
    primaryId: str
    memberIds: list[str]


class SkuCluster(BaseModel):
    id: str
    etag: str
    name: str
    variants: list[str] = Field(default_factory=list)
    coverAssetId: str | None = None
    coverThumb: str | None = None
    memberCount: int
    source: Literal["ai", "user"] = "ai"


class SkuList(BaseModel):
    items: list[SkuCluster]


class MergeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    targetId: str = Field(pattern=SKU_ID)
    sourceIds: list[str] = Field(min_length=1, max_length=20)


class SplitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assetIds: list[str] = Field(min_length=1)
    name: str | None = Field(default=None, max_length=80)


class UpdateSkuRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=80)
    coverAssetId: str | None = Field(default=None, pattern=ASSET_ID)


class SimilarResult(BaseModel):
    mode: Literal["hybrid", "text_only"]
    items: list[LibraryAssetSummary]


class LibraryLimits(BaseModel):
    maxBatchFiles: int
    maxFileBytes: int
    maxActiveAssets: int
    activeAssets: int
    maxIngestPer30Days: int
    ingested30Days: int


LibraryAsset.model_rebuild()
