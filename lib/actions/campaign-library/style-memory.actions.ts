"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import type {
  StyleMemoryPreview,
  StyleMemoryQuery,
} from "@/lib/types/campaign-library";

import {
  buildStyleMemoryQuery,
  requireCampaignLibrarySession,
} from "./campaign-library.service";

/** Base images style memory would pick for a brief, after the pinned ones (FR-042, FR-044). */
export async function previewStyleMemory(
  query: StyleMemoryQuery,
): Promise<ActionResult<StyleMemoryPreview>> {
  return withActionResult(async () => {
    await requireCampaignLibrarySession();
    const params = buildStyleMemoryQuery(query);
    return apiJson<StyleMemoryPreview>(
      `/api/v1/campaign-library/style-memory/preview?${params.toString()}`,
      { signal: AbortSignal.timeout(10_000) },
    );
  });
}
