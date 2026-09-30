"use server";

import { ActionError, type ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { BrandStatus } from "@/lib/actions/brand/brand.types";
import type { Plan } from "@/lib/types/planner";

import {
  JSON_HEADERS,
  PLANNER_API,
  revalidatePlanner,
  sanitizePlanCreate,
} from "./planner.service";

/**
 * Create a draft plan (one item per moment and product). The brand id comes
 * from the tenant's brand status when the caller does not pass it.
 */
export async function createPlan(input: unknown): Promise<ActionResult<Plan>> {
  return withActionResult(async () => {
    const raw = { ...((input ?? {}) as Record<string, unknown>) };
    if (typeof raw.brandId !== "string") {
      const brand = await apiJson<BrandStatus>("/api/v1/brand");
      if (!brand.brandId || brand.status !== "active") throw new ActionError("BRAND_KIT_NONE");
      raw.brandId = brand.brandId;
    }
    const body = sanitizePlanCreate(raw);
    const plan = await apiJson<Plan>(`${PLANNER_API}/plans`, {
      method: "POST",
      headers: JSON_HEADERS,
      body: JSON.stringify(body),
    });
    revalidatePlanner();
    return plan;
  });
}
