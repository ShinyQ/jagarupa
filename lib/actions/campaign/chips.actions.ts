"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { internalFetch, toApiError } from "@/lib/api-client";
import type { ChipItem } from "@/lib/types/campaign";

import { assertRunId, JSON_HEADERS, sanitizeChips } from "./campaign.service";

/**
 * Add reason chips to candidates of a finished run (FR-050). Refused for demo
 * sessions (`DEMO_READ_ONLY`, not on the demo allowlist) and replays.
 */
export async function addReasonChips(
  runId: string,
  chips: ChipItem[],
): Promise<ActionResult<{ stored: true }>> {
  return withActionResult(async () => {
    assertRunId(runId);
    const body = { chips: sanitizeChips(chips, 1) };
    const res = await internalFetch(`/api/v1/runs/${runId}/chips`, {
      method: "POST",
      signal: AbortSignal.timeout(10_000),
      headers: JSON_HEADERS,
      body: JSON.stringify(body),
    });
    if (!res.ok) throw await toApiError(res);
    await res.body?.cancel();
    return { stored: true as const };
  });
}
