"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import type { HealthFilterOptions } from "@/lib/types/health";

import { healthGet } from "./health.service";

/** Filter options from the tenant's own brands, channels used and allowed engines (FR-010). */
export async function getHealthOptions(): Promise<
  ActionResult<HealthFilterOptions>
> {
  return withActionResult(() =>
    healthGet<HealthFilterOptions>("/api/v1/brand-health/options", "", "options"),
  );
}
