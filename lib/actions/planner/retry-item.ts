"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { Plan } from "@/lib/types/planner";

import {
  assertEstimateKey,
  assertEtag,
  assertItemId,
  assertPlanId,
  ifMatch,
  itemPath,
  revalidatePlanner,
} from "./planner.service";

/**
 * "Buat ulang": retry or recreate one item with the `estimateKey` of the fresh
 * estimate the seller just saw (409 PLAN_ESTIMATE_STALE otherwise).
 */
export async function retryPlanItem(
  planId: string,
  etag: string,
  itemId: string,
  estimateKey: string,
): Promise<ActionResult<Plan>> {
  return withActionResult(async () => {
    assertPlanId(planId);
    assertItemId(itemId);
    assertEtag(etag);
    assertEstimateKey(estimateKey);
    const plan = await apiJson<Plan>(itemPath(planId, itemId, "retry"), {
      method: "POST",
      headers: ifMatch(etag, true),
      body: JSON.stringify({ estimateKey }),
      signal: AbortSignal.timeout(30_000),
    });
    revalidatePlanner();
    return plan;
  });
}
