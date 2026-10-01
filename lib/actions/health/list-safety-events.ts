"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { healthApiQuery } from "@/lib/health/query-params";
import type {
  HealthFilters,
  SafetyEventFilters,
  SafetyEventPage,
} from "@/lib/types/health";

import {
  healthGet,
  validateHealthFilters,
  validatePage,
  validateSafetyEventFilters,
} from "./health.service";

/** Deduplicated safety events with their run for the tenant (FR-018). */
export async function listHealthSafetyEvents(
  filters: HealthFilters,
  safetyFilters: SafetyEventFilters,
  page = 1,
  pageSize = 20,
): Promise<ActionResult<SafetyEventPage>> {
  return withActionResult(async () => {
    const valid = validateHealthFilters(filters);
    const { source, severity } = validateSafetyEventFilters(safetyFilters);
    return healthGet<SafetyEventPage>(
      "/api/v1/brand-health/safety/events",
      healthApiQuery(valid, {
        source,
        severity,
        ...validatePage(page, pageSize),
      }),
      "safety_events",
    );
  });
}
