"use server";

import { revalidatePath } from "next/cache";

import { type ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import type { RunAccepted } from "@/lib/actions/runs/runs.types";
import { apiJson } from "@/lib/api-client";

import { requireBrandSession, sanitizeKitRunInput } from "./brand.service";
import type { BrandKitRunInput, KitSuggestions } from "./brand.types";

/** Pre-selected logo, products and answers for the setup screen (FR-003). */
export async function getKitSuggestions(): Promise<ActionResult<KitSuggestions>> {
  return withActionResult(async () => {
    await requireBrandSession();
    return apiJson<KitSuggestions>("/api/v1/brand/kit/suggestions");
  });
}

/** Start a `brand_kit` run through the 001 run lifecycle; the api answers 202 (FR-005). */
export async function startBrandKitRun(
  input: BrandKitRunInput,
): Promise<ActionResult<RunAccepted>> {
  return withActionResult(async () => {
    await requireBrandSession();
    const body = { kind: "brand_kit", input: sanitizeKitRunInput(input) };
    const accepted = await apiJson<RunAccepted>("/api/v1/runs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    revalidatePath("/app/brand", "layout");
    return accepted;
  });
}
