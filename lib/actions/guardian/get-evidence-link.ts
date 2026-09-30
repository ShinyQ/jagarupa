"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { assertRunId } from "@/lib/actions/campaign/campaign.service";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { ReadLink } from "@/lib/types/images";

import { assertEvidenceRef, assertVerdictId } from "./guardian.service";

/**
 * Short-lived (15 minutes) read link for one evidence file of one verdict
 * (`evidenceRef`, `origRef`, `candRef` or `overviewRef`) after a tenant and
 * ownership check in the api (FR-051).
 */
export async function getEvidenceLink(
  runId: string,
  verdictId: string,
  ref: string,
): Promise<ActionResult<ReadLink>> {
  return withActionResult(async () => {
    assertRunId(runId);
    assertVerdictId(verdictId);
    assertEvidenceRef(ref);
    const query = new URLSearchParams({ verdictId, ref });
    return apiJson<ReadLink>(`/api/v1/runs/${runId}/guardian/evidence-link?${query.toString()}`);
  });
}
