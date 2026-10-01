"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { healthApiQuery } from "@/lib/health/query-params";
import type {
  ExportDataset,
  ExportFormat,
  HealthFilters,
} from "@/lib/types/health";

import {
  assertExportFormat,
  healthGet,
  validateHealthFilters,
} from "./health.service";

/** Sheet data of the current view; the api writes the `health.exported` audit (FR-041, FR-007). */
export async function getHealthExportDataset(
  format: ExportFormat,
  filters: HealthFilters,
): Promise<ActionResult<ExportDataset>> {
  return withActionResult(async () => {
    assertExportFormat(format);
    const valid = validateHealthFilters(filters);
    return healthGet<ExportDataset>(
      "/api/v1/brand-health/export",
      healthApiQuery(valid, { format }),
      "export",
    );
  });
}
