"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { healthApiQuery } from "@/lib/health/query-params";
import type { HealthFilters, RulePage } from "@/lib/types/health";

import {
  healthGet,
  validateHealthFilters,
  validatePage,
} from "./health.service";

/** Top violated rules, ordered by occurrences then severity (FR-019). */
export async function listHealthRules(
  filters: HealthFilters,
  page = 1,
  pageSize = 20,
): Promise<ActionResult<RulePage>> {
  return withActionResult(async () => {
    const valid = validateHealthFilters(filters);
    return healthGet<RulePage>(
      "/api/v1/brand-health/rules",
      healthApiQuery(valid, validatePage(page, pageSize)),
      "rules",
    );
  });
}
