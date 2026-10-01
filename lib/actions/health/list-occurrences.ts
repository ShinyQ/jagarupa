"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { healthApiQuery } from "@/lib/health/query-params";
import type { HealthFilters, OccurrencePage } from "@/lib/types/health";

import {
  assertHealthRuleId,
  healthGet,
  validateHealthFilters,
  validatePage,
} from "./health.service";

/** Occurrences of one rule for the tenant with run, asset and audit link ids (FR-020). */
export async function listHealthRuleOccurrences(
  ruleId: string,
  filters: HealthFilters,
  page = 1,
  pageSize = 20,
): Promise<ActionResult<OccurrencePage>> {
  return withActionResult(async () => {
    assertHealthRuleId(ruleId);
    const valid = validateHealthFilters(filters);
    return healthGet<OccurrencePage>(
      `/api/v1/brand-health/rules/${ruleId}/occurrences`,
      healthApiQuery(valid, validatePage(page, pageSize)),
      "occurrences",
    );
  });
}
