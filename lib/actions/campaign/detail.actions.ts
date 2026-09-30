"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { CampaignRunDetail } from "@/lib/types/campaign";
import type { ReadLink } from "@/lib/types/images";

import { assertCandidateId, assertRunId } from "./campaign.service";

/** Campaign detail of a run of the active tenant; also works after event expiry (FR-061). */
export async function getCampaignRun(
  runId: string,
): Promise<ActionResult<CampaignRunDetail>> {
  return withActionResult(async () => {
    assertRunId(runId);
    return apiJson<CampaignRunDetail>(`/api/v1/runs/${runId}/campaign`);
  });
}

/** Short-lived (15 minutes) read link for one candidate image after a tenant check. */
export async function getCandidateLink(
  runId: string,
  candidateId: string,
): Promise<ActionResult<ReadLink>> {
  return withActionResult(async () => {
    assertRunId(runId);
    assertCandidateId(candidateId);
    return apiJson<ReadLink>(
      `/api/v1/runs/${runId}/candidates/${candidateId}/link`,
    );
  });
}
