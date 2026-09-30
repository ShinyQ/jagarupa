"use server";

import { ActionError, type ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { Plan, PlanList, PlanState } from "@/lib/types/planner";

import { PLANNER_API } from "./planner.service";

const STATES: readonly PlanState[] = ["draft", "active", "completed", "cancelled"];

/** Plans of the active tenant, optionally filtered by state. Read. */
export async function listPlans(state?: PlanState | null): Promise<ActionResult<Plan[]>> {
  return withActionResult(async () => {
    let path = `${PLANNER_API}/plans`;
    if (state) {
      if (!STATES.includes(state)) throw new ActionError("VALIDATION_ERROR");
      path = `${path}?state=${state}`;
    }
    const list = await apiJson<PlanList>(path);
    return list.items;
  });
}
