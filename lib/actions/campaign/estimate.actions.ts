"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { CampaignEstimate } from "@/lib/types/campaign";

import { JSON_HEADERS, sanitizeBrief } from "./campaign.service";

/**
 * Render plan priced per offered engine plus the quota-aware candidate count
 * (FR-006, FR-038). Read-like: allowed for demo sessions.
 */
export async function estimateCampaign(
  brief: unknown,
): Promise<ActionResult<CampaignEstimate>> {
  return withActionResult(async () => {
    const body = sanitizeBrief(brief, true);
    return apiJson<CampaignEstimate>("/api/v1/campaigns/estimate", {
      method: "POST",
      headers: JSON_HEADERS,
      body: JSON.stringify(body),
    });
  });
}
