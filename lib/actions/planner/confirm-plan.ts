"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { Plan } from "@/lib/types/planner";

import {
  assertEstimateKey,
  assertEtag,
  assertPlanId,
  ifMatch,
  planPath,
  revalidatePlanner,
} from "./planner.service";

/**
 * Confirm the plan with the estimate the seller saw (409 PLAN_ESTIMATE_STALE
 * when prices, engine or briefs changed since).
 */
export async function confirmPlan(
  planId: string,
  etag: string,
  estimateKey: string,
): Promise<ActionResult<Plan>> {
  return withActionResult(async () => {
    assertPlanId(planId);
    assertEtag(etag);
    assertEstimateKey(estimateKey);
    const plan = await apiJson<Plan>(planPath(planId, "/confirm"), {
      method: "POST",
      headers: ifMatch(etag, true),
      body: JSON.stringify({ estimateKey }),
    });
    revalidatePlanner();
    return plan;
  });
}
