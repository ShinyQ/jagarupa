"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import type { EvalOverview } from "@/lib/types/eval";

import { opsJson } from "./ops-api";

/** Golden set versions, engines, budget defaults, schedule, active run and last 10 runs (FR-008). */
export async function getEvalOverview(): Promise<ActionResult<EvalOverview>> {
  return withActionResult(() => opsJson<EvalOverview>("/api/v1/ops/eval/overview"));
}
