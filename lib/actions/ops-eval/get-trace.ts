"use server";

import { type ActionResult, ActionError } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { type RunTrace, TRACE_RUN_ID_PATTERN } from "@/lib/types/eval";

import { opsJson } from "./ops-api";

/** Spans of one run in time order, operator only (FR-046). */
export async function getRunTrace(runId: string): Promise<ActionResult<RunTrace>> {
  return withActionResult(async () => {
    if (!TRACE_RUN_ID_PATTERN.test(runId)) throw new ActionError("RUN_NOT_FOUND");
    return opsJson<RunTrace>(`/api/v1/ops/traces/${runId}`, {
      signal: AbortSignal.timeout(20_000),
    });
  });
}
