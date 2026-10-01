"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { EVAL_RUN_ID_PATTERN, type EvalRunView } from "@/lib/types/eval";

import { assertPattern, opsJson } from "./ops-api";

/** Eval run document plus its summary when published (FR-016). */
export async function getEvalRun(
  evalRunId: string,
): Promise<ActionResult<EvalRunView>> {
  return withActionResult(async () => {
    const id = assertPattern(evalRunId, EVAL_RUN_ID_PATTERN);
    return opsJson<EvalRunView>(`/api/v1/ops/eval/runs/${id}`);
  });
}
