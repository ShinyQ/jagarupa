"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { EVAL_RUN_ID_PATTERN, type EvalResultPage } from "@/lib/types/eval";

import { assertPattern, opsJson } from "./ops-api";

const ENGINE_ID = /^[a-z0-9][a-z0-9._-]{1,60}$/;

/** Per-brief eval results with thumbnail read links valid 10 minutes (FR-016). */
export async function getEvalResults(
  evalRunId: string,
  engineId?: string | null,
): Promise<ActionResult<EvalResultPage>> {
  return withActionResult(async () => {
    const id = assertPattern(evalRunId, EVAL_RUN_ID_PATTERN);
    const qs =
      engineId && ENGINE_ID.test(engineId)
        ? `?engineId=${encodeURIComponent(engineId)}`
        : "";
    return opsJson<EvalResultPage>(`/api/v1/ops/eval/runs/${id}/results${qs}`);
  });
}
