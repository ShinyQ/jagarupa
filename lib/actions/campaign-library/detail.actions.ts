"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { CampaignDetail } from "@/lib/types/campaign-library";

import {
  assertCampaignId,
  requireCampaignLibrarySession,
} from "./campaign-library.service";

/** One approved campaign with its assets per channel and the caller's allowed actions (FR-037). */
export async function getLibraryCampaign(
  campaignId: string,
): Promise<ActionResult<CampaignDetail>> {
  return withActionResult(async () => {
    await requireCampaignLibrarySession();
    assertCampaignId(campaignId);
    return apiJson<CampaignDetail>(`/api/v1/campaign-library/campaigns/${campaignId}`);
  });
}
