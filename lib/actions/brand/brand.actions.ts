"use server";

import { type ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";

import { requireBrandSession } from "./brand.service";
import type { BrandCatalog, BrandStatus } from "./brand.types";

/** Brand status of the active tenant (kit state, draft, reminders, run cap). */
export async function getBrand(): Promise<ActionResult<BrandStatus>> {
  return withActionResult(async () => {
    await requireBrandSession();
    return apiJson<BrandStatus>("/api/v1/brand");
  });
}

/** Catalog of categories, channels, fonts, presets and registers (labels are i18n keys). */
export async function getBrandCatalog(): Promise<ActionResult<BrandCatalog>> {
  return withActionResult(async () => {
    await requireBrandSession();
    return apiJson<BrandCatalog>("/api/v1/brand/catalog");
  });
}
