"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { assertRunId } from "@/lib/actions/campaign/campaign.service";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { GuardianReport } from "@/lib/types/guardian";

/**
 * Guardian report of a campaign run of the active tenant (FR-056, FR-060,
 * FR-061). 409 `GUARDIAN_REPORT_UNAVAILABLE` while no verdict exists yet.
 */
export async function getGuardianReport(
  runId: string,
): Promise<ActionResult<GuardianReport>> {
  return withActionResult(async () => {
    assertRunId(runId);
    return apiJson<GuardianReport>(`/api/v1/runs/${runId}/guardian`);
  });
}
