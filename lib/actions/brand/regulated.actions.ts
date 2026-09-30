"use server";

import { revalidatePath } from "next/cache";

import { type ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";

import {
  assertEtag,
  requireBrandSession,
  sanitizeRegulatedPut,
} from "./brand.service";
import type { RegulatedProfile, RegulatedProfilePut } from "./brand.types";

const REGULATED_PATH = "/api/v1/brand/regulated";

/** Halal certificates and registrations (advice, not legal clearance). */
export async function getRegulatedProfile(): Promise<ActionResult<RegulatedProfile>> {
  return withActionResult(async () => {
    await requireBrandSession();
    return apiJson<RegulatedProfile>(REGULATED_PATH);
  });
}

/** Save with attestation; a never-saved profile has etag "0" (FR-048 to FR-050). */
export async function saveRegulatedProfile(
  etag: string,
  input: RegulatedProfilePut,
): Promise<ActionResult<RegulatedProfile>> {
  return withActionResult(async () => {
    await requireBrandSession();
    assertEtag(etag);
    const body = sanitizeRegulatedPut(input);
    const profile = await apiJson<RegulatedProfile>(REGULATED_PATH, {
      method: "PUT",
      headers: { "Content-Type": "application/json", "If-Match": etag },
      body: JSON.stringify(body),
    });
    revalidatePath("/app/brand", "layout");
    return profile;
  });
}
