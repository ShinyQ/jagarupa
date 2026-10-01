/**
 * Listing pack view (contracts/composer/listing-pack.v1.schema.json) and the
 * channel pack catalog view (specs/009 openapi.composer.yaml), hand-written
 * until the OpenAPI snapshot carries them. No tenant ids and no URLs: files
 * are read through short-lived links from the link operations.
 */

export const LISTING_PACK_LANGS = ["id", "en"] as const;
export type ListingPackLang = (typeof LISTING_PACK_LANGS)[number];

export const LINK_PURPOSES = ["preview", "download", "share"] as const;
export type LinkPurpose = (typeof LINK_PURPOSES)[number];
export type ZipPurpose = Exclude<LinkPurpose, "preview">;

export const COMPOSED_ASSET_ID_PATTERN = /^ca-[0-9A-Za-z]{10,40}$/;
export const PACK_CHANNEL_ID_PATTERN = /^[a-z][a-z0-9_]{2,40}$/;

export type ApprovalStatus =
  | "pending_approval"
  | "approved"
  | "withdrawn"
  | "changes_requested"
  | "not_available";

export type CompositionStatus = "done" | "pending" | "failed" | "not_applicable";

export type PackCardStatus = "composed" | "blocked" | "missing" | "pending";

export type GenerationMode = "generate" | "cutout_on_white" | "real_photo_only";

export type LockReason =
  | "approval_not_available"
  | "approval_withdrawn"
  | "open_blocker"
  | "not_eligible"
  | "missing";

export type ChannelCheckStatus =
  | "pass"
  | "fail"
  | "not_applicable"
  | "not_evaluated"
  | "delegated";

export type CheckSeverity = "BLOCKER" | "MAJOR" | "MINOR" | "INFO";

export type SafeZone = { top: number; bottom: number; left: number; right: number };

export const PLATFORM_CROP_IDS = [
  "ig_grid_3x4",
  "reel_feed_1x1",
  "meta_catalog_80",
  "story_ui_meta",
  "story_ui_tiktok",
  "story_ui_wa",
] as const;
export type PlatformCropId = (typeof PLATFORM_CROP_IDS)[number];

export type PackCheck = {
  ruleId: string;
  status: ChannelCheckStatus;
  severity: CheckSeverity;
  messageKey: string;
  verified: boolean;
};

export type PackCard = {
  channelId: string;
  labelKey: string;
  composedAssetId?: string;
  status: PackCardStatus;
  missingReason?: string;
  retakeTipKey?: string;
  generationMode: GenerationMode;
  width?: number;
  height?: number;
  bytes?: number;
  format?: "jpg" | "png";
  fileName?: string;
  safeZone?: SafeZone;
  platformCrops?: string[];
  packVerified: boolean;
  apiPublishable?: boolean;
  /**
   * Eligible and approval pending, changes requested or approved; while not
   * yet approved the first download, ZIP or share records the approval.
   */
  exportable: boolean;
  /** An open MAJOR or severity 2 item must be resolved in the action sheet first. */
  needsConfirmation?: boolean;
  lockReason?: LockReason;
  checks: PackCheck[];
  uploadGuideKey?: string;
  maxCount?: number;
};

export type PackCaption = {
  lang: ListingPackLang;
  text: string;
  hashtags?: string[];
};

export type ListingPack = {
  schemaVersion: 1;
  runId: string;
  approval: ApprovalStatus;
  composition: CompositionStatus;
  catalogVersion: number;
  cards: PackCard[];
  captions: PackCaption[];
  zipAvailable?: boolean;
};

/** 15-minute per-blob read link for a composed file or the ZIP. */
export type PackReadLink = {
  url: string;
  expiresAt: string;
  fileName: string;
  bytes: number;
};

export type ChannelCatalogEntry = {
  channelId: string;
  labelKey: string;
  group: string;
  width: number;
  height: number;
  ratio: string;
  generationMode: GenerationMode;
  overlaysAllowed: boolean;
  maxFileKb?: number;
  verified: boolean;
  confidence?: "Official" | "Official-edu" | "Secondary" | "UNVERIFIED";
  uploadGuideKey?: string;
  apiPublishable?: boolean;
};

export type ChannelCatalogView = {
  catalogVersion: number;
  channels: ChannelCatalogEntry[];
};

/** Instagram 3:4 is offered only as a manual-upload download (FR-053, CH-027). */
export const MANUAL_UPLOAD_ONLY_CHANNELS: readonly string[] = ["ig_feed_3x4"];

/** `composer.asset_ready` event payload (run-event.composer.patch.json). */
export type ComposerAssetReadyData = {
  channelId: string;
  composedAssetId?: string;
  status: "composed" | "blocked" | "missing";
  width?: number;
  height?: number;
  bytes?: number;
  format?: "jpg" | "png";
  reasonCode?: string;
  attempt?: number;
};

/** `composer.completed` event payload (run-event.composer.patch.json). */
export type ComposerCompletedData = {
  composed: number;
  missing: number;
  blocked: number;
  catalogVersion: number;
  attempt?: number;
};
