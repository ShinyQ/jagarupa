"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { PlanEstimate } from "@/lib/types/planner";

import { assertPlanId, planPath } from "./planner.service";

/**
 * Price every item and return the `estimateKey` that confirm and "Buat ulang"
 * must send back. Read-like: it does not change the plan etag.
 */
export async function estimatePlan(planId: string): Promise<ActionResult<PlanEstimate>> {
  return withActionResult(async () => {
    assertPlanId(planId);
    return apiJson<PlanEstimate>(planPath(planId, "/estimate"), {
      method: "POST",
      signal: AbortSignal.timeout(30_000),
    });
  });
}
