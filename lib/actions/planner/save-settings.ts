"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type { PlannerSettings } from "@/lib/types/planner";

import {
  JSON_HEADERS,
  PLANNER_API,
  revalidatePlanner,
  sanitizeSettings,
} from "./planner.service";

/** Save planner settings; refused for demo sessions (DEMO_READ_ONLY). */
export async function savePlannerSettings(
  input: unknown,
  etag?: string | null,
): Promise<ActionResult<PlannerSettings>> {
  return withActionResult(async () => {
    const body = sanitizeSettings(input);
    const headers: Record<string, string> = { ...JSON_HEADERS };
    if (typeof etag === "string" && etag.length > 0 && etag.length <= 100) {
      headers["If-Match"] = etag;
    }
    const saved = await apiJson<PlannerSettings>(`${PLANNER_API}/settings`, {
      method: "PUT",
      headers,
      body: JSON.stringify(body),
    });
    revalidatePlanner();
    return saved;
  });
}
