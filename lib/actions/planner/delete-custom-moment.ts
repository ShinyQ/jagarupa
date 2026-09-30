"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import { assertCustomMomentId, PLANNER_API, revalidatePlanner } from "./planner.service";

/** Delete a custom moment (409 CUSTOM_MOMENT_IN_USE while an unfinished item uses it). */
export async function deleteCustomMoment(customMomentId: string): Promise<ActionResult<null>> {
  return withActionResult(async () => {
    assertCustomMomentId(customMomentId);
    await apiJson<void>(`${PLANNER_API}/custom-moments/${customMomentId}`, {
      method: "DELETE",
    });
    revalidatePlanner();
    return null;
  });
}
