"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { internalFetch, toApiError } from "@/lib/api-client";
import type { PickRequest } from "@/lib/types/campaign";

import {
  assertCandidateId,
  assertRunId,
  JSON_HEADERS,
  sanitizeChips,
} from "./campaign.service";

/**
 * Submit the pick once while the run awaits it (FR-040), optionally with
 * reason chips for any candidate (FR-050). The api answers 202 without a body;
 * duplicates return `PICK_NOT_AWAITED`.
 */
export async function pickCandidate(
  runId: string,
  request: PickRequest,
): Promise<ActionResult<{ accepted: true }>> {
  return withActionResult(async () => {
    assertRunId(runId);
    assertCandidateId(request?.candidateId);
    const chips = sanitizeChips(request.chips, 0);
    const body: PickRequest = {
      candidateId: request.candidateId,
      ...(chips.length > 0 ? { chips } : {}),
    };
    const res = await internalFetch(`/api/v1/runs/${runId}/pick`, {
      method: "POST",
      signal: AbortSignal.timeout(10_000),
      headers: JSON_HEADERS,
      body: JSON.stringify(body),
    });
    if (!res.ok) throw await toApiError(res);
    await res.body?.cancel();
    return { accepted: true as const };
  });
}
