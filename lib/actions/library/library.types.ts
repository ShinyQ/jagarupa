import type { components } from "@/lib/api-client/generated/schema";

/**
 * Library types. Response shapes come from the generated OpenAPI types
 * (`bun run gen:api`); the nested LibraryAssetView objects, which the api
 * publishes as free-form objects, and the request bodies (stricter than the
 * generated ones) are hand-written from
 * specs/003-smart-asset-library/contracts/ and contracts/library/.
 */

type Schemas = components["schemas"];

export const LIBRARY_BATCH_ID_PATTERN = /^lb-[0-9A-Za-z]{10,40}$/;
export const LIBRARY_ASSET_ID_PATTERN = /^la-[0-9A-Za-z]{10,40}$/;
export const LIBRARY_SKU_ID_PATTERN = /^sku-[0-9A-Za-z]{10,40}$/;
export const SHA256_PATTERN = /^[0-9a-f]{64}$/;

export const LIBRARY_CATEGORIES = [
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
] as const;
export type LibraryCategory = (typeof LIBRARY_CATEGORIES)[number];

export const LIBRARY_MIMES = [
  "image/jpeg",
  "image/png",
  "image/webp",
  "image/heic",
  "image/heif",
] as const;
export type LibraryMime = (typeof LIBRARY_MIMES)[number];

export const QUALITY_BANDS = ["good", "fair", "poor"] as const;
export type QualityBand = (typeof QUALITY_BANDS)[number];

export const CUTOUT_STATUSES = [
  "none",
  "ready",
  "needs_review",
  "failed",
] as const;
export type CutoutStatus = (typeof CUTOUT_STATUSES)[number];

export const CUTOUT_REASONS = [
  "fg_too_small",
  "fg_too_large",
  "multiple_objects",
  "touches_edge",
  "holes",
  "segmenter_error",
] as const;
export type CutoutReason = (typeof CUTOUT_REASONS)[number];

export const CONSENT_STATUSES = [
  "not_applicable",
  "unknown",
  "granted",
  "declined",
] as const;
export type ConsentStatus = (typeof CONSENT_STATUSES)[number];

/** Status filter values accepted by the list operation. */
export const LIST_STATUSES = [
  "processing",
  "ready",
  "needs_review",
  "duplicate",
  "quarantined",
  "failed",
] as const;
export type ListStatus = (typeof LIST_STATUSES)[number];

/** Every asset status stored on the record. */
export type AssetStatus =
  | "uploaded"
  | "processing"
  | "ready"
  | "needs_review"
  | "duplicate"
  | "quarantined"
  | "failed"
  | "deleted";

export const RETAKE_TIP_IDS = [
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
] as const;

export type UploadSlot = "photo" | "logo";

export const CONSENT_ATTESTATION_KEY = "library.consent.attest.v1";

// Batches

export type CreateBatchFile = {
  clientId: string;
  fileName: string;
  mime: LibraryMime;
  bytes: number;
  sha256: string;
  slot: UploadSlot;
};

export type CreateBatchRequest = {
  retakeOf?: string;
  files: CreateBatchFile[];
};

export type BatchItemAction = "upload" | "exists" | "rejected";

export type BatchItem = Schemas["BatchItemResult"];

export type LibraryBatch = Schemas["BatchView"];

export type IngestAccepted = Schemas["IngestAccepted"];

// Assets

export type ReadLinks = Schemas["ReadLinks"];

export type LibraryAssetSummary = Schemas["LibraryAssetSummary"];

export type AssetGroup = Schemas["AssetGroup"];

export type AssetPage = Schemas["AssetPage"];

export type AssetDescription = {
  captionId: string;
  captionEn: string;
  scene?: string | null;
  props?: string[];
  tags: string[];
  hasText: boolean;
  ocrText?: string | null;
};

export type DominantColor = { hex: string; ratio: number };

export type AssetQuality = {
  score: number;
  band: QualityBand;
  blur: number;
  exposure: number;
  resolution: number;
  framing: number;
  retakeTipIds: string[];
};

export type AssetPeople = {
  count: number;
  consent: ConsentStatus;
  consentBy?: string | null;
  consentAt?: string | null;
};

export type AssetCutout = {
  status: CutoutStatus;
  reasons: CutoutReason[];
  foregroundRatio?: number | null;
  bbox?: number[] | null;
  segmenter?: string | null;
};

export type AssetSafety = {
  status: "pending" | "pass" | "needs_review" | "quarantined";
  maxSeverity?: number | null;
  categories?: string[];
  confirmedBy?: string | null;
};

export type AssetDuplicate = {
  groupId: string | null;
  isPrimary: boolean;
  primaryId: string | null;
  notDuplicateOf: string[];
};

export type AssetLineage = {
  batchId: string;
  runIds: string[];
  uploadedBy: string;
  source: "upload" | "retake" | "seed";
  retakeOf?: string | null;
  fileName: string;
  uploadedAt: string;
};

export type AssetFailure = { code?: string; step?: string; at?: string };

export type UserEditableField =
  "category" | "productName" | "variant" | "tags" | "skuClusterId";

/** Generated view with the free-form nested objects typed from LibraryAsset v1. */
export type LibraryAssetView = Omit<
  Schemas["LibraryAssetView"],
  | "description"
  | "dominantColors"
  | "quality"
  | "people"
  | "cutout"
  | "safety"
  | "duplicate"
  | "lineage"
  | "failure"
  | "userEdited"
> & {
  description?: AssetDescription | null;
  dominantColors?: DominantColor[];
  quality?: AssetQuality | null;
  people: AssetPeople;
  cutout: AssetCutout;
  safety: AssetSafety;
  duplicate: AssetDuplicate;
  lineage: AssetLineage;
  failure?: AssetFailure | null;
  userEdited: UserEditableField[];
};

export type UpdateAssetRequest = {
  category?: LibraryCategory;
  productName?: string | null;
  variant?: string | null;
  tags?: string[];
  skuClusterId?: string | null;
};

export type ConsentDecision = "granted" | "declined";

export type ConsentRequest = {
  consent: ConsentDecision;
  attestation: typeof CONSENT_ATTESTATION_KEY;
};

export type DuplicateOverrideAction = "not_duplicate" | "make_primary";

export type DuplicateGroup = Schemas["DuplicateGroup"];

export type ListAssetsQuery = {
  q?: string;
  category?: LibraryCategory[];
  skuClusterId?: string;
  /** `retake` ("Perlu foto ulang") lists fair and poor together. */
  qualityBand?: QualityBand | "retake";
  cutoutStatus?: CutoutStatus;
  people?: boolean;
  consent?: ConsentStatus;
  status?: ListStatus;
  includeDuplicates?: boolean;
  groupBy?: "none" | "category" | "sku";
  cursor?: string;
  limit?: number;
};

// Products (SKU clusters)

export type SkuCluster = Schemas["SkuCluster"];

export type SkuList = Schemas["SkuList"];

export type MergeRequest = { targetId: string; sourceIds: string[] };

export type SplitRequest = { assetIds: string[]; name?: string };

export type UpdateSkuRequest = { name?: string; coverAssetId?: string };

// Similar and limits

export type SimilarQuery = {
  category?: LibraryCategory[];
  compositionEligible?: boolean;
  limit?: number;
};

export type SimilarResult = Schemas["SimilarResult"];

export type LibraryLimits = Schemas["LibraryLimits"];

// Run event `library.asset_processed` (research R14)

export type AssetProcessedStatus =
  "ready" | "needs_review" | "duplicate" | "quarantined" | "failed";

export type AssetProcessedData = {
  assetId: string;
  status: AssetProcessedStatus;
  category?: LibraryCategory;
  qualityBand?: QualityBand;
  skuClusterId?: string;
  duplicateOf?: string;
  reasonCode?: string;
  processed: number;
  total: number;
};

export function isLibraryCategory(value: unknown): value is LibraryCategory {
  return (
    typeof value === "string" &&
    (LIBRARY_CATEGORIES as readonly string[]).includes(value)
  );
}

/** "Perlu foto ulang" covers both fair and poor bands (US2-4). */
export const RETAKE_BANDS: readonly QualityBand[] = ["fair", "poor"];
