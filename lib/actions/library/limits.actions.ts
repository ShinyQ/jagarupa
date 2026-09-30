"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";

import { requireLibrarySession } from "./library.service";
import type { LibraryLimits } from "./library.types";

/** Library caps and current usage (FR-005). */
export async function getLibraryLimits(): Promise<ActionResult<LibraryLimits>> {
  return withActionResult(async () => {
    await requireLibrarySession();
    return apiJson<LibraryLimits>("/api/v1/library/limits");
  });
}
