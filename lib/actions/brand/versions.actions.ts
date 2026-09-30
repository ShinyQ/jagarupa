"use server";

import { revalidatePath } from "next/cache";

import { type ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";

import { assertVersion, requireBrandSession } from "./brand.service";
import type {
  KitVersionList,
  KitVersionSummary,
  KitVersionView,
  ReadLink,
} from "./brand.types";

/** Confirmed versions, newest first (FR-039). */
export async function listKitVersions(): Promise<ActionResult<KitVersionSummary[]>> {
  return withActionResult(async () => {
    await requireBrandSession();
    const list = await apiJson<KitVersionList>("/api/v1/brand/kit/versions");
    return list.items ?? [];
  });
}

export async function getKitVersion(
  version: number,
): Promise<ActionResult<KitVersionView>> {
  return withActionResult(async () => {
    await requireBrandSession();
    assertVersion(version);
    return apiJson<KitVersionView>(`/api/v1/brand/kit/versions/${version}`);
  });
}

/** Rollback creates version N+1 with the content of `version` (FR-040). */
export async function rollbackKitVersion(
  version: number,
): Promise<ActionResult<KitVersionSummary>> {
  return withActionResult(async () => {
    await requireBrandSession();
    assertVersion(version);
    const summary = await apiJson<KitVersionSummary>(
      `/api/v1/brand/kit/versions/${version}/rollback`,
      { method: "POST", signal: AbortSignal.timeout(30_000) },
    );
    revalidatePath("/app/brand", "layout");
    return summary;
  });
}

/** Short-lived read link for the brand book of a version (FR-046, FR-047). */
export async function getBrandbookLink(
  version: number,
  lang: "id" | "en" = "id",
): Promise<ActionResult<ReadLink>> {
  return withActionResult(async () => {
    await requireBrandSession();
    assertVersion(version);
    const safeLang = lang === "en" ? "en" : "id";
    return apiJson<ReadLink>(
      `/api/v1/brand/kit/versions/${version}/brandbook?lang=${safeLang}`,
    );
  });
}
