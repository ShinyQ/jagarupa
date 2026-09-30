"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { Plan } from "@/lib/types/planner";

import { assertPlanId, planPath } from "./planner.service";

/** One plan with items, totals and its etag. Read. */
export async function getPlan(planId: string): Promise<ActionResult<Plan>> {
  return withActionResult(async () => {
    assertPlanId(planId);
    return apiJson<Plan>(planPath(planId));
  });
}
