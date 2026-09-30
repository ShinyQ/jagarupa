"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import {
  healthGet,
  validateOpsFilters,
  validatePage,
} from "@/lib/actions/health/health.service";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { opsApiQuery } from "@/lib/health/query-params";
import {
  OPS_TENANT_SORTS,
  type OperatorTenantPage,
  type OpsFilters,
  type OpsTenantSort,
} from "@/lib/types/health";

/** Aggregate row per tenant, sortable and paginated (FR-044). */
export async function listOpsTenantHealth(
  filters: OpsFilters,
  sort: OpsTenantSort = "mtdUsd",
  page = 1,
  pageSize = 20,
): Promise<ActionResult<OperatorTenantPage>> {
  return withActionResult(async () => {
    const { engineId: _engineId, ...valid } = validateOpsFilters(filters);
    const safeSort = (OPS_TENANT_SORTS as readonly string[]).includes(sort)
      ? sort
      : "mtdUsd";
    return healthGet<OperatorTenantPage>(
      "/api/v1/ops/brand-health/tenants",
      opsApiQuery(valid, { sort: safeSort, ...validatePage(page, pageSize) }),
      "ops-tenants",
    );
  });
}
