"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { healthApiQuery } from "@/lib/health/query-params";
import type { EngineBreakdown, HealthFilters } from "@/lib/types/health";

import { healthGet, validateHealthFilters } from "./health.service";

/** Per image engine breakdown for the tenant (FR-029); the engine filter does not apply. */
export async function getHealthEngines(
  filters: HealthFilters,
): Promise<ActionResult<EngineBreakdown>> {
  return withActionResult(async () => {
    const { engineId: _engineId, ...valid } = validateHealthFilters(filters);
    return healthGet<EngineBreakdown>(
      "/api/v1/brand-health/engines",
      healthApiQuery(valid),
      "engines",
    );
  });
}
