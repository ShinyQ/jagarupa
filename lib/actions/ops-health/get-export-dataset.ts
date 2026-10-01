"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import {
  assertExportFormat,
  healthGet,
  validateOpsFilters,
} from "@/lib/actions/health/health.service";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { opsApiQuery } from "@/lib/health/query-params";
import type { ExportDataset, ExportFormat, OpsFilters } from "@/lib/types/health";

/** Operator sheet data (platform, tenants, engines, budget); audited by the api with scope platform. */
export async function getOpsHealthExportDataset(
  format: ExportFormat,
  filters: OpsFilters,
): Promise<ActionResult<ExportDataset>> {
  return withActionResult(async () => {
    assertExportFormat(format);
    const { engineId: _engineId, ...valid } = validateOpsFilters(filters);
    return healthGet<ExportDataset>(
      "/api/v1/ops/brand-health/export",
      opsApiQuery(valid, { format }),
      "ops-export",
    );
  });
}
