"use server";

import { revalidatePath } from "next/cache";

import { type ActionResult, ActionError } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";

import { loadTenantContext } from "./tenancy.service";
import type {
  ImageEngineList,
  Locale,
  SettingsData,
  Tenant,
  TenantSettingsPatch,
} from "./tenancy.types";

const LOCALES: readonly Locale[] = ["id", "en"];

/** Tenant settings plus the platform engine catalog for the settings screen. */
export async function getSettingsData(): Promise<ActionResult<SettingsData>> {
  return withActionResult(async () => {
    const ctx = await loadTenantContext();
    const engines = await apiJson<ImageEngineList>("/api/v1/image-engines");
    return {
      tenant: ctx.tenant,
      engines: engines.items,
      canEdit: ctx.permissions.includes("settings.update"),
      demo: ctx.demo,
    };
  });
}

function sanitizePatch(input: TenantSettingsPatch): TenantSettingsPatch {
  const patch: TenantSettingsPatch = {};
  if (typeof input.imageEngineDefault === "string") {
    patch.imageEngineDefault = input.imageEngineDefault;
  }
  if (Array.isArray(input.imageEnginesAllowed)) {
    patch.imageEnginesAllowed = input.imageEnginesAllowed.filter(
      (id): id is string => typeof id === "string",
    );
  }
  if (input.locale && LOCALES.includes(input.locale)) {
    patch.locale = input.locale;
  }
  return patch;
}

/** Owner-only settings update; the api audits the change (FR-026). */
export async function updateTenantSettings(
  input: TenantSettingsPatch,
): Promise<ActionResult<Tenant>> {
  return withActionResult(async () => {
    const patch = sanitizePatch(input);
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
