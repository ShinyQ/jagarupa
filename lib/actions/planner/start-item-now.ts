"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { Plan } from "@/lib/types/planner";

import {
  assertEtag,
  assertItemId,
  assertPlanId,
  ifMatch,
  itemPath,
  revalidatePlanner,
} from "./planner.service";

/** "Buat sekarang": make the item due now; the dispatcher admits it on its next tick. */
export async function startPlanItemNow(
  planId: string,
  etag: string,
  itemId: string,
): Promise<ActionResult<Plan>> {
  return withActionResult(async () => {
    assertPlanId(planId);
    assertItemId(itemId);
    assertEtag(etag);
    const plan = await apiJson<Plan>(itemPath(planId, itemId, "start-now"), {
      method: "POST",
      headers: ifMatch(etag),
    });
    revalidatePlanner();
    return plan;
  });
}
