import "server-only";

import { ActionError } from "@/lib/actions/action-result";
import { readSession } from "@/lib/actions/auth/auth.repository";

import {
  CUTOUT_STATUSES,
  CONSENT_STATUSES,
  isLibraryCategory,
  LIBRARY_ASSET_ID_PATTERN,
  LIBRARY_BATCH_ID_PATTERN,
  LIBRARY_SKU_ID_PATTERN,
  LIST_STATUSES,
  type ListAssetsQuery,
  QUALITY_BANDS,
} from "./library.types";

/** Every library action needs a signed session with an active tenant. */
export async function requireLibrarySession(): Promise<void> {
  const session = await readSession();
  if (!session) throw new ActionError("UNAUTHENTICATED");
  if (!session.activeTenantId) throw new ActionError("NO_ACCESS");
}

/** Client-supplied ids are checked before they reach a path (unknown ids read as not found). */
export function assertAssetId(id: unknown): asserts id is string {
  if (typeof id !== "string" || !LIBRARY_ASSET_ID_PATTERN.test(id)) {
    throw new ActionError("NOT_FOUND");
  }
}

export function assertBatchId(id: unknown): asserts id is string {
  if (typeof id !== "string" || !LIBRARY_BATCH_ID_PATTERN.test(id)) {
    throw new ActionError("NOT_FOUND");
  }
}

export function assertSkuId(id: unknown): asserts id is string {
  if (typeof id !== "string" || !LIBRARY_SKU_ID_PATTERN.test(id)) {
    throw new ActionError("NOT_FOUND");
  }
}

export function assertEtag(etag: unknown): asserts etag is string {
  if (typeof etag !== "string" || etag.length === 0 || etag.length > 200) {
    throw new ActionError("VALIDATION_ERROR");
  }
}

function includes<T extends string>(list: readonly T[], value: unknown): value is T {
  return typeof value === "string" && (list as readonly string[]).includes(value);
}

export function clampInt(
  value: unknown,
  min: number,
  max: number,
  fallback: number,
): number {
  const n = typeof value === "number" ? Math.round(value) : Number.NaN;
  if (!Number.isFinite(n)) return fallback;
  return Math.min(max, Math.max(min, n));
}

/** Build the api query string for `GET /api/v1/library/assets`, dropping invalid values. */
export function buildListQuery(query: ListAssetsQuery): URLSearchParams {
  const params = new URLSearchParams();
  const q = query.q?.trim().slice(0, 200);
  if (q) params.set("q", q);
  for (const category of query.category ?? []) {
    if (isLibraryCategory(category)) params.append("category", category);
  }
  if (query.skuClusterId && LIBRARY_SKU_ID_PATTERN.test(query.skuClusterId)) {
    params.set("skuClusterId", query.skuClusterId);
  }
  if (includes(QUALITY_BANDS, query.qualityBand)) {
    params.set("qualityBand", query.qualityBand);
  }
  if (includes(CUTOUT_STATUSES, query.cutoutStatus)) {
    params.set("cutoutStatus", query.cutoutStatus);
  }
  if (typeof query.people === "boolean") params.set("people", String(query.people));
  if (includes(CONSENT_STATUSES, query.consent)) params.set("consent", query.consent);
  if (includes(LIST_STATUSES, query.status)) params.set("status", query.status);
  if (query.includeDuplicates) params.set("includeDuplicates", "true");
  if (query.groupBy === "category" || query.groupBy === "sku") {
    params.set("groupBy", query.groupBy);
  }
  if (typeof query.cursor === "string" && query.cursor.length > 0) {
    params.set("cursor", query.cursor.slice(0, 2000));
  }
  params.set("limit", String(clampInt(query.limit, 1, 60, 30)));
  return params;
}
