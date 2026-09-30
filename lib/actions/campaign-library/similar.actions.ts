"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { SimilarPage, SimilarRequest } from "@/lib/types/campaign-library";

import {
  requireCampaignLibrarySession,
  sanitizeSimilarRequest,
} from "./campaign-library.service";

/**
 * "Mirip ini" over approved campaign assets or composition-eligible library
 * photos (FR-038). Read-equivalent POST, also allowed for demo sessions.
 */
export async function findSimilarCampaignAssets(
  request: SimilarRequest,
): Promise<ActionResult<SimilarPage>> {
  return withActionResult(async () => {
    await requireCampaignLibrarySession();
    const body = sanitizeSimilarRequest(request);
    return apiJson<SimilarPage>("/api/v1/campaign-library/similar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(15_000),
    });
  });
}
