"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { CustomMoment, CustomMomentList } from "@/lib/types/planner";

import { PLANNER_API } from "./planner.service";

/** The seller's own moments (at most 10). Read. */
export async function listCustomMoments(): Promise<ActionResult<CustomMoment[]>> {
  return withActionResult(async () => {
    const list = await apiJson<CustomMomentList>(`${PLANNER_API}/custom-moments`);
    return list.items;
  });
}
