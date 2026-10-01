"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import type { EvalTile } from "@/lib/types/health";

import { healthGet } from "./health.service";

/** Latest valid golden-set eval summary with targets and history (FR-033). */
export async function getHealthEval(): Promise<ActionResult<EvalTile>> {
  return withActionResult(() =>
    healthGet<EvalTile>("/api/v1/brand-health/eval", "", "eval"),
  );
}
