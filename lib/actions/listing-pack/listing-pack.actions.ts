"use server";

import { ActionError, type ActionResult } from "@/lib/actions/action-result";
import { assertRunId } from "@/lib/actions/campaign/campaign.service";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import {
  type ChannelCatalogView,
  COMPOSED_ASSET_ID_PATTERN,
  LINK_PURPOSES,
  type LinkPurpose,
  LISTING_PACK_LANGS,
  type ListingPack,
  type ListingPackLang,
  type PackReadLink,
  type ZipPurpose,
} from "@/lib/types/listing-pack";

function langParam(lang: unknown): ListingPackLang {
  return (LISTING_PACK_LANGS as readonly unknown[]).includes(lang)
    ? (lang as ListingPackLang)
    : "id";
}

function assertPurpose(purpose: unknown, allowPreview: boolean): asserts purpose is LinkPurpose {
  if (
    !(LINK_PURPOSES as readonly unknown[]).includes(purpose) ||
    (!allowPreview && purpose === "preview")
  ) {
    throw new ActionError("VALIDATION_ERROR", "Invalid link purpose", { field: "purpose" });
  }
}

/** Listing pack view of a run of the active tenant (FR-047). */
export async function getListingPack(
  runId: string,
  lang: ListingPackLang,
): Promise<ActionResult<ListingPack>> {
  return withActionResult(async () => {
    assertRunId(runId);
    return apiJson<ListingPack>(
      `/api/v1/runs/${runId}/listing-pack?lang=${langParam(lang)}`,
    );
  });
}

/**
 * 15-minute read link for one composed file. `download` and `share` are
 * refused with EXPORT_LOCKED until the run is approved and are audited by
 * the api (FR-049, FR-054).
 */
export async function getAssetLink(
  runId: string,
  composedAssetId: string,
  purpose: LinkPurpose,
): Promise<ActionResult<PackReadLink>> {
  return withActionResult(async () => {
    assertRunId(runId);
    if (typeof composedAssetId !== "string" || !COMPOSED_ASSET_ID_PATTERN.test(composedAssetId)) {
      throw new ActionError("NOT_FOUND");
    }
    assertPurpose(purpose, true);
    return apiJson<PackReadLink>(
      `/api/v1/runs/${runId}/listing-pack/assets/${composedAssetId}/link?purpose=${purpose}`,
    );
  });
}

/** Read link for the ZIP of every exportable file plus captions and the upload guide (FR-050). */
export async function getZipLink(
  runId: string,
  purpose: ZipPurpose,
): Promise<ActionResult<PackReadLink>> {
  return withActionResult(async () => {
    assertRunId(runId);
    assertPurpose(purpose, false);
    // The first request may build the ZIP server-side.
    return apiJson<PackReadLink>(
      `/api/v1/runs/${runId}/listing-pack/zip?purpose=${purpose}`,
      { signal: AbortSignal.timeout(30_000) },
    );
  });
}

/** Channel pack catalog view (ids, sizes, verified flags, upload guide keys). */
export async function getChannelCatalog(
  lang: ListingPackLang,
): Promise<ActionResult<ChannelCatalogView>> {
  return withActionResult(async () =>
    apiJson<ChannelCatalogView>(`/api/v1/channel-packs?lang=${langParam(lang)}`),
  );
}
