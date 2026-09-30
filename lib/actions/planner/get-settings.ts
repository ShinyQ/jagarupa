"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { PlannerSettings } from "@/lib/types/planner";

import { PLANNER_API } from "./planner.service";

/** Planner settings (time zone, province, reminders) with their etag. Read. */
export async function getPlannerSettings(): Promise<ActionResult<PlannerSettings>> {
  return withActionResult(() => apiJson<PlannerSettings>(`${PLANNER_API}/settings`));
}
