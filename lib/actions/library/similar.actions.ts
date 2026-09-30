"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";

import {
  assertAssetId,
  clampInt,
  requireLibrarySession,
} from "./library.service";
import {
  isLibraryCategory,
  type SimilarQuery,
  type SimilarResult,
} from "./library.types";

/** "Mirip ini": up to 12 similar assets of the active tenant (FR-045). */
export async function findSimilarLibraryAssets(
  assetId: string,
  query: SimilarQuery = {},
): Promise<ActionResult<SimilarResult>> {
  return withActionResult(async () => {
    await requireLibrarySession();
    assertAssetId(assetId);
    const params = new URLSearchParams();
    for (const category of query.category ?? []) {
      if (isLibraryCategory(category)) params.append("category", category);
    }
    if (query.compositionEligible) params.set("compositionEligible", "true");
    params.set("limit", String(clampInt(query.limit, 1, 12, 12)));
    return apiJson<SimilarResult>(
      `/api/v1/library/assets/${assetId}/similar?${params.toString()}`,
      { signal: AbortSignal.timeout(15_000) },
    );
  });
}
