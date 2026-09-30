"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { Plan } from "@/lib/types/planner";

import { assertEtag, assertPlanId, ifMatch, planPath, revalidatePlanner } from "./planner.service";

/** Cancel the plan: unstarted items are cancelled, running ones stopped and refunded. */
export async function cancelPlan(planId: string, etag: string): Promise<ActionResult<Plan>> {
  return withActionResult(async () => {
    assertPlanId(planId);
    assertEtag(etag);
    const plan = await apiJson<Plan>(planPath(planId, "/cancel"), {
      method: "POST",
      headers: ifMatch(etag),
    });
    revalidatePlanner();
    return plan;
  });
}
