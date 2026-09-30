"use server";

import { revalidatePath } from "next/cache";

import { type ActionResult, ActionError } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";

import {
  assertAssetId,
  assertEtag,
  assertSkuId,
  requireLibrarySession,
} from "./library.service";
import type {
  MergeRequest,
  SkuCluster,
  SkuList,
  SplitRequest,
  UpdateSkuRequest,
} from "./library.types";

function revalidateLibrary() {
  revalidatePath("/app/library", "layout");
}

/** Products (SKU clusters) of the active tenant with counts and cover thumbnails. */
export async function listSkuClusters(): Promise<ActionResult<SkuCluster[]>> {
  return withActionResult(async () => {
    await requireLibrarySession();
    const list = await apiJson<SkuList>("/api/v1/library/skus");
    return list.items ?? [];
  });
}

/** Merge products into the chosen target (FR-034). */
export async function mergeSkuClusters(
  input: MergeRequest,
): Promise<ActionResult<SkuCluster>> {
  return withActionResult(async () => {
    await requireLibrarySession();
    assertSkuId(input?.targetId);
    const sourceIds = Array.isArray(input.sourceIds) ? input.sourceIds : [];
    if (sourceIds.length < 1 || sourceIds.length > 20) {
      throw new ActionError("VALIDATION_ERROR");
    }
    sourceIds.forEach((id) => assertSkuId(id));
    if (sourceIds.includes(input.targetId)) {
      throw new ActionError("LIBRARY_INVALID_OPERATION", undefined, {
        reason: "merge_into_self",
      });
    }
    const body: MergeRequest = { targetId: input.targetId, sourceIds };
    const target = await apiJson<SkuCluster>("/api/v1/library/skus/merge", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    revalidateLibrary();
    return target;
  });
}

/** Rename a product or set its cover (FR-034). */
export async function updateSkuCluster(
  skuId: string,
  etag: string,
  patch: UpdateSkuRequest,
): Promise<ActionResult<SkuCluster>> {
  return withActionResult(async () => {
    await requireLibrarySession();
    assertSkuId(skuId);
    assertEtag(etag);
    const body: UpdateSkuRequest = {};
    if (patch.name !== undefined) {
      const name = typeof patch.name === "string" ? patch.name.trim() : "";
      if (name.length < 1 || name.length > 80) {
        throw new ActionError("VALIDATION_ERROR");
      }
      body.name = name;
    }
    if (patch.coverAssetId !== undefined) {
      assertAssetId(patch.coverAssetId);
      body.coverAssetId = patch.coverAssetId;
    }
    if (Object.keys(body).length === 0) throw new ActionError("VALIDATION_ERROR");
    const sku = await apiJson<SkuCluster>(`/api/v1/library/skus/${skuId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json", "If-Match": etag },
      body: JSON.stringify(body),
    });
    revalidateLibrary();
    return sku;
  });
}

/** Split the selected assets into a new product (FR-034). */
export async function splitSkuCluster(
  skuId: string,
  input: SplitRequest,
): Promise<ActionResult<SkuCluster>> {
  return withActionResult(async () => {
    await requireLibrarySession();
    assertSkuId(skuId);
    const assetIds = Array.isArray(input?.assetIds) ? input.assetIds : [];
    if (assetIds.length < 1 || assetIds.length > 300) {
      throw new ActionError("VALIDATION_ERROR");
    }
    assetIds.forEach((id) => assertAssetId(id));
    const body: SplitRequest = { assetIds: [...new Set(assetIds)] };
    const name = typeof input.name === "string" ? input.name.trim() : "";
    if (name.length > 80) throw new ActionError("VALIDATION_ERROR");
    if (name) body.name = name;
    const sku = await apiJson<SkuCluster>(
      `/api/v1/library/skus/${skuId}/split`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      },
    );
    revalidateLibrary();
    return sku;
  });
}
