/**
 * Hand-written mirrors of the 011 campaign library surface
 * (specs/011-campaign-library-mcp/contracts/openapi.campaign-library.yaml).
 * The api sends empty strings instead of null. Tenant ids never appear here.
 */

export const CAMPAIGN_ID_PATTERN = /^cr-[0-9A-Za-z]{10,40}$/;
export const CAMPAIGN_PAGE_SIZE = 24;
export const CAMPAIGN_TOTAL_CAP = 1000;
export const MAX_STYLE_REFS = 2;

export const LIBRARY_CAMPAIGN_GOALS = ["promo", "new_product", "occasion", "awareness"] as const;
export type LibraryCampaignGoal = (typeof LIBRARY_CAMPAIGN_GOALS)[number];

export type CampaignCard = {
  campaignId: string;
  runId: string;
  label: string;
  goal: LibraryCampaignGoal;
  occasion: string;
  skuId: string;
  productName: string;
  channelIds: string[];
  approvedAssetCount: number;
  /** ISO date-time. */
  approvedAt: string;
  bestFinalScore: number;
  coverAssetId: string;
  /** 001 read link, at most 15 minutes. */
  coverUrl: string;
};

export type CampaignPage = {
  items: CampaignCard[];
  nextCursor: string;
  /** Count for the current filters, capped at 1000. */
  total: number;
};

export type CampaignListQuery = {
  channelId?: string;
  occasion?: string;
  skuId?: string;
  /** `YYYY-MM-DD`. */
  approvedFrom?: string;
  approvedTo?: string;
  search?: string;
  limit?: number;
  cursor?: string;
};

export type CampaignAsset = {
  /** approved_campaign entry, role composed. */
  assetId: string;
  /** approved_campaign entry, role base (used when reused as a style reference). */
  baseAssetId: string;
  channelId: string;
  finalScore: number;
  width: number;
  height: number;
  url: string;
  altText: string;
};

export type CampaignApproverRole = "owner";

export type CampaignDetail = {
  campaign: CampaignCard;
  brandId: string;
  brief: {
    goal: string;
    occasion: string;
    skuId: string;
    channelIds: string[];
  };
  assets: CampaignAsset[];
  approverRoles: CampaignApproverRole[];
  actions: {
    canReuseStyle: boolean;
    canViewAudit: boolean;
    /** Present only when `canViewAudit`. */
    auditRecordId?: string;
  };
};

export const SIMILAR_SCOPES = ["approved", "library"] as const;
export type SimilarScope = (typeof SIMILAR_SCOPES)[number];

export const SIMILAR_REASONS = [
  "same_product",
  "same_channel",
  "same_occasion",
  "visual_match",
  "text_match",
  "same_preset",
] as const;
export type SimilarReason = (typeof SIMILAR_REASONS)[number];

export type SimilarRequest = {
  assetId?: string;
  queryText?: string;
  scope?: SimilarScope;
  channelId?: string;
  occasion?: string;
  skuId?: string;
  topK?: number;
};

export type SimilarItem = {
  assetId: string;
  kind: "approved_campaign" | "library";
  role: "composed" | "base" | "none";
  campaignId: string;
  channelId: string;
  score: number;
  reasons: SimilarReason[];
  url: string;
  altText: string;
};

export type SimilarPage = {
  items: SimilarItem[];
  fallback: "none" | "text_only";
};

export type StyleMemoryQuery = {
  brandId: string;
  skuId?: string;
  occasion?: string;
  channelIds?: string[];
  presetId?: string;
  pinned?: string[];
};

export type StyleRefSource = "pinned" | "memory";

export type StyleMemoryRef = {
  /** Base role asset. */
  assetId: string;
  campaignId: string;
  source: StyleRefSource;
  url: string;
};

export type StyleMemoryPreview = {
  enabled: boolean;
  reason: "ok" | "no_approved_campaigns" | "slots_full";
  refs: StyleMemoryRef[];
};

