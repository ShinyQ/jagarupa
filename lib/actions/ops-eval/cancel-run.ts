"use server";

import { revalidatePath } from "next/cache";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { EVAL_RUN_ID_PATTERN } from "@/lib/types/eval";

import { assertPattern, jsonInit, opsJson } from "./ops-api";

/** Cancel an active eval run; it finishes as `partial`. */
export async function cancelEvalRun(
  evalRunId: string,
): Promise<ActionResult<{ evalRunId: string }>> {
  return withActionResult(async () => {
    const id = assertPattern(evalRunId, EVAL_RUN_ID_PATTERN);
    await opsJson<unknown>(`/api/v1/ops/eval/runs/${id}/cancel`, jsonInit("POST"));
    revalidatePath(`/ops/eval/runs/${id}`);
    revalidatePath("/ops/eval");
    return { evalRunId: id };
  });
}
