"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { RunRules } from "@/lib/types/rules";

import { assertRunId } from "./rules.service";

/** Rules snapshot, findings by stage, open MAJOR findings and confirmations of a run (T048). */
export async function getRunRules(
  runId: string,
): Promise<ActionResult<RunRules>> {
  return withActionResult(async () => {
    assertRunId(runId);
    return apiJson<RunRules>(`/api/v1/runs/${runId}/rules`);
  });
}
