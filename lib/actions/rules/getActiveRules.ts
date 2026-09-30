"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { ResolvedRules } from "@/lib/types/rules";

import { brandQuery } from "./rules.service";

/** Resolved packs a pre-check would use today for the tenant and a brand (default the active brand). */
export async function getActiveRules(
  brandId?: string,
): Promise<ActionResult<ResolvedRules>> {
  return withActionResult(async () =>
    apiJson<ResolvedRules>(`/api/v1/rules/active${brandQuery(brandId)}`),
  );
}
