"use server";

import { type ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";

import { assertVersion, requireBrandSession } from "./brand.service";
import type { ResolvedBrand } from "./brand.types";

/** Resolved Brand (active or exact version); 404 BRAND_KIT_NONE without an active kit. */
export async function getResolvedBrand(
  version?: number,
): Promise<ActionResult<ResolvedBrand>> {
  return withActionResult(async () => {
    await requireBrandSession();
    if (version !== undefined) assertVersion(version);
    const query = version !== undefined ? `?version=${version}` : "";
    return apiJson<ResolvedBrand>(`/api/v1/brand/resolved${query}`);
  });
}
