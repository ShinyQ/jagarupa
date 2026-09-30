"use server";

import { ActionError, type ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import { SKU_ID_PATTERN } from "@/lib/types/campaign";
import {
  OCCURRENCE_ID_PATTERN,
  type Plan,
  PLAN_ITEM_ID_PATTERN,
  PLANNER_LIMITS,
  type PlanPatch,
} from "@/lib/types/planner";

import {
  applyItemEdit,
  assertEtag,
  assertItemId,
  assertPlanId,
  ifMatch,
  planPath,
  revalidatePlanner,
  sanitizeSeriesLook,
} from "./planner.service";

function ids(
  value: unknown,
  pattern: RegExp,
  field: string,
  max: number = PLANNER_LIMITS.maxItemsPerPlan,
): string[] | undefined {
  if (value === undefined || value === null) return undefined;
  if (!Array.isArray(value) || value.length > max) {
    throw new ActionError("VALIDATION_ERROR", "Invalid plan patch", { field });
  }
  for (const id of value) {
    if (typeof id !== "string" || !pattern.test(id)) {
      throw new ActionError("VALIDATION_ERROR", "Invalid plan patch", { field });
    }
  }
  return [...new Set(value as string[])];
}

async function send(planId: string, etag: string, body: PlanPatch): Promise<Plan> {
  const plan = await apiJson<Plan>(planPath(planId), {
    method: "PATCH",
    headers: ifMatch(etag, true),
    body: JSON.stringify(body),
  });
  revalidatePlanner();
  return plan;
}

/** Plan-level edit: name, series look, add moments or products, remove items. */
export async function patchPlan(
  planId: string,
  etag: string,
  patch: unknown,
): Promise<ActionResult<Plan>> {
  return withActionResult(async () => {
    assertPlanId(planId);
    assertEtag(etag);
    const raw = (patch ?? {}) as Record<string, unknown>;
    const body: PlanPatch = {};
    if (typeof raw.name === "string") {
      const name = raw.name.trim();
      if (name.length === 0 || name.length > PLANNER_LIMITS.maxPlanNameLength) {
        throw new ActionError("VALIDATION_ERROR", "Invalid plan name", { field: "name" });
      }
      body.name = name;
    }
    if (raw.seriesLook !== undefined) body.seriesLook = sanitizeSeriesLook(raw.seriesLook);
    const addOccurrenceIds = ids(raw.addOccurrenceIds, OCCURRENCE_ID_PATTERN, "addOccurrenceIds");
    if (addOccurrenceIds?.length) body.addOccurrenceIds = addOccurrenceIds;
    const addSkus = ids(
      raw.addProductSkuClusterIds,
      SKU_ID_PATTERN,
      "addProductSkuClusterIds",
      PLANNER_LIMITS.maxProductsPerPlan,
    );
    if (addSkus?.length) body.addProductSkuClusterIds = addSkus;
    const removeItemIds = ids(raw.removeItemIds, PLAN_ITEM_ID_PATTERN, "removeItemIds");
    if (removeItemIds?.length) body.removeItemIds = removeItemIds;
    return send(planId, etag, body);
  });
}

/**
 * Edit one item's brief fields, channels, start mode or confirmed MAJOR rules.
 * The stored brief is read first so only the bounded fields change.
 */
export async function editPlanItem(
  planId: string,
  etag: string,
  itemId: string,
  edit: unknown,
): Promise<ActionResult<Plan>> {
  return withActionResult(async () => {
    assertPlanId(planId);
    assertItemId(itemId);
    assertEtag(etag);
    const current = await apiJson<Plan>(planPath(planId));
    if (current.etag !== etag) {
      throw new ActionError("PLAN_STALE", "Plan changed", { etag: current.etag });
    }
    const item = current.items.find((i) => i.itemId === itemId);
    if (!item) throw new ActionError("PLAN_ITEM_NOT_FOUND");
    return send(planId, etag, { editItems: [applyItemEdit(item, edit)] });
  });
}
