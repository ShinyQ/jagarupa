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

/** "Batalkan item": cancel one item (a running item's run is cancelled and refunded). */
export async function cancelPlanItem(
  planId: string,
  etag: string,
  itemId: string,
): Promise<ActionResult<Plan>> {
  return withActionResult(async () => {
    assertPlanId(planId);
    assertItemId(itemId);
    assertEtag(etag);
    const plan = await apiJson<Plan>(itemPath(planId, itemId, "cancel"), {
      method: "POST",
      headers: ifMatch(etag),
    });
    revalidatePlanner();
    return plan;
  });
}
