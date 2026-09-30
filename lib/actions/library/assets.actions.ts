"use server";

import { revalidatePath } from "next/cache";

import { type ActionResult, ActionError } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";

import {
  assertAssetId,
  assertEtag,
  buildListQuery,
  requireLibrarySession,
} from "./library.service";
import {
  type AssetPage,
  CONSENT_ATTESTATION_KEY,
  type ConsentDecision,
  type DuplicateGroup,
  type DuplicateOverrideAction,
  isLibraryCategory,
  LIBRARY_SKU_ID_PATTERN,
  type LibraryAssetView,
  type ListAssetsQuery,
  type UpdateAssetRequest,
} from "./library.types";

const LIBRARY_PATH = "/app/library";

function revalidateLibrary() {
  revalidatePath(LIBRARY_PATH, "layout");
}

type RetakeCursor = { poor: string | null; fair: string | null };

const RETAKE_CURSOR_PREFIX = "rt.";

function decodeRetakeCursor(cursor: string | undefined): RetakeCursor | null {
  if (!cursor) return { poor: "", fair: "" };
  if (!cursor.startsWith(RETAKE_CURSOR_PREFIX)) return null;
  try {
    const parsed = JSON.parse(
      Buffer.from(cursor.slice(RETAKE_CURSOR_PREFIX.length), "base64url").toString(
        "utf8",
      ),
    ) as Partial<RetakeCursor>;
    return {
      poor: typeof parsed.poor === "string" ? parsed.poor : null,
      fair: typeof parsed.fair === "string" ? parsed.fair : null,
    };
  } catch {
    return null;
  }
}

function encodeRetakeCursor(cursor: RetakeCursor): string | null {
  if (cursor.poor === null && cursor.fair === null) return null;
  return (
    RETAKE_CURSOR_PREFIX +
    Buffer.from(JSON.stringify(cursor), "utf8").toString("base64url")
  );
}

async function fetchPage(query: ListAssetsQuery): Promise<AssetPage> {
  const params = buildListQuery(query);
  return apiJson<AssetPage>(`/api/v1/library/assets?${params.toString()}`, {
    signal: AbortSignal.timeout(15_000),
  });
}

/**
 * "Perlu foto ulang" lists fair and poor together: the api accepts one band,
 * so both are fetched and merged, with a composite cursor.
 */
async function listRetakePage(query: ListAssetsQuery): Promise<AssetPage> {
  const cursor = decodeRetakeCursor(query.cursor);
  if (!cursor) throw new ActionError("VALIDATION_ERROR");
  const half = Math.max(1, Math.ceil((query.limit ?? 30) / 2));
  const load = (band: "poor" | "fair", at: string | null) =>
    at === null
      ? Promise.resolve<AssetPage>({ items: [], nextCursor: null })
      : fetchPage({
          ...query,
          qualityBand: band,
          groupBy: "none",
          cursor: at || undefined,
          limit: half,
        });
  const [poor, fair] = await Promise.all([
    load("poor", cursor.poor),
    load("fair", cursor.fair),
  ]);
  const seen = new Set<string>();
  const items = [...poor.items, ...fair.items].filter((item) => {
    if (seen.has(item.id)) return false;
    seen.add(item.id);
    return true;
  });
  return {
    items,
    groups: null,
    nextCursor: encodeRetakeCursor({
      poor: poor.nextCursor ?? null,
      fair: fair.nextCursor ?? null,
    }),
    linksExpireAt: poor.linksExpireAt ?? fair.linksExpireAt ?? null,
  };
}

/** Paged list or hybrid search of the active tenant's library (FR-028, FR-031, FR-032). */
export async function listLibraryAssets(
  query: ListAssetsQuery = {},
): Promise<ActionResult<AssetPage>> {
  return withActionResult(async () => {
    await requireLibrarySession();
    if (query.qualityBand === "retake") return listRetakePage(query);
    return fetchPage(query);
  });
}

export async function getLibraryAsset(
  assetId: string,
): Promise<ActionResult<LibraryAssetView>> {
  return withActionResult(async () => {
    await requireLibrarySession();
    assertAssetId(assetId);
    return apiJson<LibraryAssetView>(`/api/v1/library/assets/${assetId}`);
  });
}

function trimmedOrNull(value: unknown): string | null {
  if (value === null) return null;
  if (typeof value !== "string") throw new ActionError("VALIDATION_ERROR");
  const trimmed = value.trim();
  if (trimmed.length > 80) throw new ActionError("VALIDATION_ERROR");
  return trimmed.length > 0 ? trimmed : null;
}

function sanitizeUpdate(patch: UpdateAssetRequest): UpdateAssetRequest {
  const body: UpdateAssetRequest = {};
  if (patch.category !== undefined) {
    if (!isLibraryCategory(patch.category)) throw new ActionError("VALIDATION_ERROR");
    body.category = patch.category;
  }
  if (patch.productName !== undefined) body.productName = trimmedOrNull(patch.productName);
  if (patch.variant !== undefined) body.variant = trimmedOrNull(patch.variant);
  if (patch.tags !== undefined) {
    if (!Array.isArray(patch.tags) || patch.tags.length > 20) {
      throw new ActionError("VALIDATION_ERROR");
    }
    const tags = [
      ...new Set(
        patch.tags.map((tag) => {
          if (typeof tag !== "string") throw new ActionError("VALIDATION_ERROR");
          return tag.trim();
        }),
      ),
    ].filter((tag) => tag.length > 0);
    if (tags.some((tag) => tag.length > 40)) throw new ActionError("VALIDATION_ERROR");
    body.tags = tags;
  }
  if (patch.skuClusterId !== undefined) {
    if (
      patch.skuClusterId !== null &&
      (typeof patch.skuClusterId !== "string" ||
        !LIBRARY_SKU_ID_PATTERN.test(patch.skuClusterId))
    ) {
      throw new ActionError("VALIDATION_ERROR");
    }
    body.skuClusterId = patch.skuClusterId;
  }
  if (Object.keys(body).length === 0) throw new ActionError("VALIDATION_ERROR");
  return body;
}

/** Edit category, product name, variant, tags or product membership (FR-033, FR-039). */
export async function updateLibraryAsset(
  assetId: string,
  etag: string,
  patch: UpdateAssetRequest,
): Promise<ActionResult<LibraryAssetView>> {
  return withActionResult(async () => {
    await requireLibrarySession();
    assertAssetId(assetId);
    assertEtag(etag);
    const view = await apiJson<LibraryAssetView>(
      `/api/v1/library/assets/${assetId}`,
      {
        method: "PATCH",
        headers: { "Content-Type": "application/json", "If-Match": etag },
        body: JSON.stringify(sanitizeUpdate(patch)),
      },
    );
    revalidateLibrary();
    return view;
  });
}

/** Hard delete with tombstone (FR-037). Refused for demo sessions. */
export async function deleteLibraryAsset(
  assetId: string,
  etag: string,
): Promise<ActionResult<{ deleted: true }>> {
  return withActionResult(async () => {
    await requireLibrarySession();
    assertAssetId(assetId);
    assertEtag(etag);
    await apiJson<void>(`/api/v1/library/assets/${assetId}`, {
      method: "DELETE",
      headers: { "If-Match": etag },
    });
    revalidateLibrary();
    return { deleted: true as const };
  });
}

/** Record the owner's consent decision with the attestation key (FR-040). */
export async function setLibraryAssetConsent(
  assetId: string,
  etag: string,
  consent: ConsentDecision,
): Promise<ActionResult<LibraryAssetView>> {
  return withActionResult(async () => {
    await requireLibrarySession();
    assertAssetId(assetId);
    assertEtag(etag);
    if (consent !== "granted" && consent !== "declined") {
      throw new ActionError("VALIDATION_ERROR");
    }
    const view = await apiJson<LibraryAssetView>(
      `/api/v1/library/assets/${assetId}/consent`,
      {
        method: "PUT",
        headers: { "Content-Type": "application/json", "If-Match": etag },
        body: JSON.stringify({ consent, attestation: CONSENT_ATTESTATION_KEY }),
      },
    );
    revalidateLibrary();
    return view;
  });
}

/** Confirm a severity-2 safety flag so the asset becomes usable. */
export async function confirmLibraryAssetSafety(
  assetId: string,
  etag: string,
): Promise<ActionResult<LibraryAssetView>> {
  return withActionResult(async () => {
    await requireLibrarySession();
    assertAssetId(assetId);
    assertEtag(etag);
    const view = await apiJson<LibraryAssetView>(
      `/api/v1/library/assets/${assetId}/safety-confirm`,
      { method: "POST", headers: { "If-Match": etag } },
    );
    revalidateLibrary();
    return view;
  });
}

/** Choose a different primary or split an asset out of its duplicate group (FR-035). */
export async function overrideLibraryDuplicate(
  assetId: string,
  action: DuplicateOverrideAction,
): Promise<ActionResult<DuplicateGroup>> {
  return withActionResult(async () => {
    await requireLibrarySession();
    assertAssetId(assetId);
    if (action !== "not_duplicate" && action !== "make_primary") {
      throw new ActionError("VALIDATION_ERROR");
    }
    const group = await apiJson<DuplicateGroup>(
      `/api/v1/library/assets/${assetId}/duplicate-override`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action }),
      },
    );
    revalidateLibrary();
    return group;
  });
}
