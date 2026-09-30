"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { healthApiQuery } from "@/lib/health/query-params";
import type { HealthFilters, TenantHealthSnapshot } from "@/lib/types/health";

import { healthGet, validateHealthFilters } from "./health.service";

/**
 * Health snapshot of the active tenant for the filters (FR-011, FR-014 to
 * FR-031). `refresh` asks the api to bypass its cache; within 30 s of the
 * last compute it returns the cached snapshot with `cached: true` (FR-012).
 */
export async function getTenantHealth(
  filters: HealthFilters,
  options: { refresh?: boolean } = {},
): Promise<ActionResult<TenantHealthSnapshot>> {
  return withActionResult(async () => {
    const valid = validateHealthFilters(filters);
    return healthGet<TenantHealthSnapshot>(
      "/api/v1/brand-health",
      healthApiQuery(valid, { refresh: options.refresh === true }),
      "snapshot",
    );
  });
}
