"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { healthGet, validateOpsFilters } from "@/lib/actions/health/health.service";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { opsApiQuery } from "@/lib/health/query-params";
import type { OperatorHealthSnapshot, OpsFilters } from "@/lib/types/health";

/**
 * Operator overview: platform totals, budget, engine quota and eval tile
 * (FR-043 to FR-046). `internalFetch` adds `X-JR-Platform-Ops` only for
 * flagged sessions; the api re-checks its allowlist and audits refusals.
 */
export async function getOpsHealthOverview(
  filters: OpsFilters,
  options: { refresh?: boolean } = {},
): Promise<ActionResult<OperatorHealthSnapshot>> {
  return withActionResult(async () => {
    const valid = validateOpsFilters(filters);
    return healthGet<OperatorHealthSnapshot>(
      "/api/v1/ops/brand-health",
      opsApiQuery(valid, { refresh: options.refresh === true }),
      "ops",
    );
  });
}
