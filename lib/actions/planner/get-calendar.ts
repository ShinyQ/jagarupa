"use server";

import { ActionError, type ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import { type CalendarView, MONTH_PATTERN } from "@/lib/types/planner";

import { PLANNER_API } from "./planner.service";

/** Moments of 1 month or a quarter from `from` (YYYY-MM, default current month). Read. */
export async function getPlannerCalendar(
  from?: string | null,
  months: 1 | 3 = 1,
): Promise<ActionResult<CalendarView>> {
  return withActionResult(async () => {
    const query = new URLSearchParams({ months: months === 3 ? "3" : "1" });
    if (from) {
      if (!MONTH_PATTERN.test(from)) throw new ActionError("PLANNER_PERIOD_INVALID");
      query.set("from", from);
    }
    return apiJson<CalendarView>(`${PLANNER_API}/calendar?${query.toString()}`);
  });
}
