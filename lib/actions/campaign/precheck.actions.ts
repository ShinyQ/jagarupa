"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { PrecheckResult } from "@/lib/types/campaign";

import { JSON_HEADERS, sanitizeBrief } from "./campaign.service";

/**
 * On-demand rules pre-check of claims and promo fields (FR-010). Starts no
 * run and never calls G1. Read-like: allowed for demo sessions.
 */
export async function precheckCampaign(
  brief: unknown,
): Promise<ActionResult<PrecheckResult>> {
  return withActionResult(async () => {
    const body = sanitizeBrief(brief, true);
    return apiJson<PrecheckResult>("/api/v1/campaigns/precheck", {
      method: "POST",
      headers: JSON_HEADERS,
      body: JSON.stringify(body),
    });
  });
}
