"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { CustomMoment } from "@/lib/types/planner";

import {
  assertCustomMomentId,
  JSON_HEADERS,
  PLANNER_API,
  revalidatePlanner,
  sanitizeCustomMoment,
} from "./planner.service";

/**
 * Create a custom moment, or update one when `customMomentId` is given. The
 * api screens the name with the input gate; refused for demo sessions.
 */
export async function saveCustomMoment(
  input: unknown,
  customMomentId?: string | null,
): Promise<ActionResult<CustomMoment>> {
  return withActionResult(async () => {
    const body = sanitizeCustomMoment(input);
    let path = `${PLANNER_API}/custom-moments`;
    if (customMomentId) {
      assertCustomMomentId(customMomentId);
      path = `${path}/${customMomentId}`;
    }
    const saved = await apiJson<CustomMoment>(path, {
      method: customMomentId ? "PUT" : "POST",
      headers: JSON_HEADERS,
      body: JSON.stringify(body),
    });
    revalidatePlanner();
    return saved;
  });
}
