"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { SeriesCheck } from "@/lib/types/planner";

import { assertPlanId, planPath } from "./planner.service";

/**
 * Series consistency of the finished items (advice only). It may store the
 * result on the plan and change its etag, so callers refetch the plan after.
 */
export async function getSeriesCheck(planId: string): Promise<ActionResult<SeriesCheck>> {
  return withActionResult(async () => {
    assertPlanId(planId);
    return apiJson<SeriesCheck>(planPath(planId, "/series-check"), {
      signal: AbortSignal.timeout(30_000),
    });
  });
}
