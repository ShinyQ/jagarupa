"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { CampaignOptions } from "@/lib/types/campaign";

/** Brief form options for the active tenant (FR-002, FR-004, FR-038). */
export async function getCampaignOptions(): Promise<ActionResult<CampaignOptions>> {
  return withActionResult(() =>
    apiJson<CampaignOptions>("/api/v1/campaigns/options"),
  );
}
