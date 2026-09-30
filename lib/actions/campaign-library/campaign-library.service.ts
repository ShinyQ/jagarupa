import "server-only";

import { ActionError } from "@/lib/actions/action-result";
import { readSession } from "@/lib/actions/auth/auth.repository";
import {
  ASSET_ID_PATTERN,
  CHANNEL_ID_PATTERN,
  PRESET_ID_PATTERN,
  SKU_ID_PATTERN,
} from "@/lib/types/campaign";
import {
  CAMPAIGN_ID_PATTERN,
  CAMPAIGN_PAGE_SIZE,
  type CampaignListQuery,
  MAX_STYLE_REFS,
  SIMILAR_SCOPES,
  type SimilarRequest,
  type SimilarScope,
  type StyleMemoryQuery,
} from "@/lib/types/campaign-library";

const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const OCCASION_PATTERN = /^[a-z0-9_]{1,40}$/;
const BRAND_ID_PATTERN = /^[A-Za-z0-9_-]{1,60}$/;
const MAX_CHANNELS = 10;

/** Every campaign library action needs a signed session with an active tenant. */
export async function requireCampaignLibrarySession(): Promise<void> {
  const session = await readSession();
  if (!session) throw new ActionError("UNAUTHENTICATED");
  if (!session.activeTenantId) throw new ActionError("NO_ACCESS");
}

/** Unknown or malformed campaign ids read as not found (no disclosure). */
export function assertCampaignId(id: unknown): asserts id is string {
  if (typeof id !== "string" || !CAMPAIGN_ID_PATTERN.test(id)) {
    throw new ActionError("CAMPAIGN_LIBRARY_NOT_FOUND");
  }
}

function clampInt(value: unknown, min: number, max: number, fallback: number): number {
  const n = typeof value === "number" ? Math.round(value) : Number.NaN;
  if (!Number.isFinite(n)) return fallback;
  return Math.min(max, Math.max(min, n));
}

function valid(pattern: RegExp, value: unknown): value is string {
  return typeof value === "string" && pattern.test(value);
}

/** Query string for `GET /api/v1/campaign-library/campaigns`, dropping invalid values. */
export function buildCampaignListQuery(query: CampaignListQuery): URLSearchParams {
  const params = new URLSearchParams();
  if (valid(CHANNEL_ID_PATTERN, query.channelId)) params.set("channelId", query.channelId);
  if (valid(OCCASION_PATTERN, query.occasion)) params.set("occasion", query.occasion);
  if (valid(SKU_ID_PATTERN, query.skuId)) params.set("skuId", query.skuId);
  if (valid(DATE_PATTERN, query.approvedFrom)) params.set("approvedFrom", query.approvedFrom);
  if (valid(DATE_PATTERN, query.approvedTo)) params.set("approvedTo", query.approvedTo);
  const search = typeof query.search === "string" ? query.search.trim().slice(0, 100) : "";
  if (search) params.set("search", search);
  if (typeof query.cursor === "string" && query.cursor.length > 0) {
    params.set("cursor", query.cursor.slice(0, 200));
  }
  params.set("limit", String(clampInt(query.limit, 1, 50, CAMPAIGN_PAGE_SIZE)));
  return params;
}

/** Body for `POST /api/v1/campaign-library/similar` (flat, defaults applied by the api). */
export function sanitizeSimilarRequest(input: SimilarRequest): Required<SimilarRequest> {
  const assetId = valid(ASSET_ID_PATTERN, input?.assetId) ? input.assetId : "";
  const queryText =
    typeof input?.queryText === "string" ? input.queryText.trim().slice(0, 1000) : "";
  if (!assetId && !queryText) throw new ActionError("VALIDATION_ERROR");
  const scope: SimilarScope = (SIMILAR_SCOPES as readonly string[]).includes(
    input?.scope ?? "",
  )
    ? (input.scope as SimilarScope)
    : "approved";
  return {
    assetId,
    queryText: assetId ? "" : queryText,
    scope,
    channelId: valid(CHANNEL_ID_PATTERN, input?.channelId) ? input.channelId : "",
    occasion: valid(OCCASION_PATTERN, input?.occasion) ? input.occasion : "",
    skuId: valid(SKU_ID_PATTERN, input?.skuId) ? input.skuId : "",
    topK: clampInt(input?.topK, 1, 12, 12),
  };
}

/** Query string for `GET /api/v1/campaign-library/style-memory/preview`. */
export function buildStyleMemoryQuery(query: StyleMemoryQuery): URLSearchParams {
  if (!valid(BRAND_ID_PATTERN, query?.brandId)) throw new ActionError("VALIDATION_ERROR");
  const params = new URLSearchParams({ brandId: query.brandId });
  if (valid(SKU_ID_PATTERN, query.skuId)) params.set("skuId", query.skuId);
  if (valid(OCCASION_PATTERN, query.occasion) && query.occasion !== "none") {
    params.set("occasion", query.occasion);
  }
  const channels = [...new Set(query.channelIds ?? [])]
    .filter((id) => valid(CHANNEL_ID_PATTERN, id))
    .slice(0, MAX_CHANNELS);
  for (const id of channels) params.append("channelIds", id);
  if (valid(PRESET_ID_PATTERN, query.presetId) && query.presetId !== "auto") {
    params.set("presetId", query.presetId);
  }
  const pinned = [...new Set(query.pinned ?? [])].filter((id) => valid(ASSET_ID_PATTERN, id));
  if (pinned.length > MAX_STYLE_REFS) throw new ActionError("STYLE_REF_LIMIT");
  for (const id of pinned) params.append("pinned", id);
  return params;
}
