"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { CampaignListQuery, CampaignPage } from "@/lib/types/campaign-library";

import {
  buildCampaignListQuery,
  requireCampaignLibrarySession,
} from "./campaign-library.service";

/** Approved campaigns of the active tenant, newest approval first, cursor paged (FR-035, FR-036). */
export async function listLibraryCampaigns(
  query: CampaignListQuery = {},
): Promise<ActionResult<CampaignPage>> {
  return withActionResult(async () => {
    await requireCampaignLibrarySession();
    const params = buildCampaignListQuery(query);
    return apiJson<CampaignPage>(`/api/v1/campaign-library/campaigns?${params.toString()}`);
  });
}
