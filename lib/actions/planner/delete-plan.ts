"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import { assertEtag, assertPlanId, ifMatch, planPath, revalidatePlanner } from "./planner.service";

/** Delete a draft plan (409 PLAN_NOT_EDITABLE once confirmed). */
export async function deletePlan(planId: string, etag: string): Promise<ActionResult<null>> {
  return withActionResult(async () => {
    assertPlanId(planId);
    assertEtag(etag);
    await apiJson<void>(planPath(planId), { method: "DELETE", headers: ifMatch(etag) });
    revalidatePlanner();
    return null;
  });
}
