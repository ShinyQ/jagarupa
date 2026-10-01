"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import type { EvalRunPage, EvalSuite } from "@/lib/types/eval";

import { opsJson } from "./ops-api";

const CURSOR = /^[A-Za-z0-9_=.:-]{1,400}$/;

/** One page of eval runs, newest first. */
export async function listEvalRuns(
  input: { cursor?: string | null; suite?: EvalSuite | null } = {},
): Promise<ActionResult<EvalRunPage>> {
  return withActionResult(async () => {
    const query = new URLSearchParams();
    if (input.cursor && CURSOR.test(input.cursor)) query.set("cursor", input.cursor);
    if (input.suite === "full" || input.suite === "must_refuse") {
      query.set("suite", input.suite);
    }
    const qs = query.toString();
    return opsJson<EvalRunPage>(`/api/v1/ops/eval/runs${qs ? `?${qs}` : ""}`);
  });
}
