"use server";

import { revalidatePath } from "next/cache";

import { type ActionResult, ActionError } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import type { Tenant } from "@/lib/actions/tenancy/tenancy.types";
import { apiJson } from "@/lib/api-client";
import { ENGINE_ID_PATTERN, type EngineSettingsPatch } from "@/lib/types/images";

function sanitize(input: EngineSettingsPatch): EngineSettingsPatch {
  const patch: EngineSettingsPatch = {};
  if (typeof input.imageEngineDefault === "string") {
    if (!ENGINE_ID_PATTERN.test(input.imageEngineDefault)) {
      throw new ActionError("VALIDATION_ERROR");
    }
    patch.imageEngineDefault = input.imageEngineDefault;
  }
  if (Array.isArray(input.imageEnginesAllowed)) {
    const allowed = [
      ...new Set(
        input.imageEnginesAllowed.filter(
          (id): id is string => typeof id === "string" && ENGINE_ID_PATTERN.test(id),
        ),
      ),
    ];
    if (allowed.length === 0) throw new ActionError("VALIDATION_ERROR");
    patch.imageEnginesAllowed = allowed;
  }
  if (typeof input.imageAutoFallback === "boolean") {
    patch.imageAutoFallback = input.imageAutoFallback;
  }
  return patch;
}

/** Owner-only engine settings update through the 001 settings endpoint (FR-011, FR-012). */
export async function updateEngineSettings(
  input: EngineSettingsPatch,
): Promise<ActionResult<Tenant>> {
  return withActionResult(async () => {
    const patch = sanitize(input);
    if (Object.keys(patch).length === 0) {
      throw new ActionError("VALIDATION_ERROR");
    }
    const tenant = await apiJson<Tenant>("/api/v1/tenant/settings", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(patch),
    });
    revalidatePath("/app", "layout");
    return tenant;
  });
}
