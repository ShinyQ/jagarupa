"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { Plan } from "@/lib/types/planner";

import { assertEtag, assertPlanId, ifMatch, planPath } from "./planner.service";

/** Rules pre-check and input gate for every item; findings land on the items. */
export async function precheckPlan(planId: string, etag: string): Promise<ActionResult<Plan>> {
  return withActionResult(async () => {
    assertPlanId(planId);
    assertEtag(etag);
    const plan = await apiJson<Plan>(planPath(planId, "/precheck"), {
      method: "POST",
      headers: ifMatch(etag),
      signal: AbortSignal.timeout(30_000),
    });
    // No revalidation: the caller keeps the returned plan (revalidating the open page would
    // hand the review a new plan object and re-run the pre-check in a loop).
    return plan;
  });
}
