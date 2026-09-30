"use server";

import { revalidatePath } from "next/cache";

import { type ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";

import {
  assertEtag,
  requireBrandSession,
  sanitizeDraftPatch,
} from "./brand.service";
import type { KitDraft, KitDraftPatch, KitVersionSummary } from "./brand.types";

const DRAFT_PATH = "/api/v1/brand/kit/draft";

function revalidateBrand() {
  revalidatePath("/app/brand", "layout");
}

/** Current draft; `null` when the tenant has none (404 NOT_FOUND from the api). */
export async function getKitDraft(): Promise<ActionResult<KitDraft | null>> {
  return withActionResult(async () => {
    await requireBrandSession();
    try {
      return await apiJson<KitDraft>(DRAFT_PATH);
    } catch (error) {
      if ((error as { code?: string })?.code === "NOT_FOUND") return null;
      throw error;
    }
  });
}

/** "Ubah": copy the active version into a new draft (409 BRANDKIT_DRAFT_EXISTS). */
export async function createKitDraft(): Promise<ActionResult<KitDraft>> {
  return withActionResult(async () => {
    await requireBrandSession();
    const draft = await apiJson<KitDraft>(DRAFT_PATH, { method: "POST" });
    revalidateBrand();
    return draft;
  });
}

/** Edit the draft with optimistic concurrency (412 BRANDKIT_CONFLICT on a stale etag). */
export async function updateKitDraft(
  etag: string,
  patch: KitDraftPatch,
): Promise<ActionResult<KitDraft>> {
  return withActionResult(async () => {
    await requireBrandSession();
    assertEtag(etag);
    const body = sanitizeDraftPatch(patch);
    return apiJson<KitDraft>(DRAFT_PATH, {
      method: "PATCH",
      headers: { "Content-Type": "application/json", "If-Match": etag },
      body: JSON.stringify(body),
    });
  });
}

export async function discardKitDraft(etag: string): Promise<ActionResult<null>> {
  return withActionResult(async () => {
    await requireBrandSession();
    assertEtag(etag);
    await apiJson<void>(DRAFT_PATH, {
      method: "DELETE",
      headers: { "If-Match": etag },
    });
    revalidateBrand();
    return null;
  });
}

/** "Pakai Brand Kit ini": confirm the draft into the next active version (FR-037). */
export async function confirmKitDraft(
  etag: string,
): Promise<ActionResult<KitVersionSummary>> {
  return withActionResult(async () => {
    await requireBrandSession();
    assertEtag(etag);
    const summary = await apiJson<KitVersionSummary>(`${DRAFT_PATH}/confirm`, {
      method: "POST",
      headers: { "If-Match": etag },
      signal: AbortSignal.timeout(30_000),
    });
    revalidateBrand();
    return summary;
  });
}
