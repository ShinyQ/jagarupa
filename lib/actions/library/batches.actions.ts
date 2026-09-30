"use server";

import { revalidatePath } from "next/cache";

import { type ActionResult, ActionError } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";

import {
  assertAssetId,
  assertBatchId,
  requireLibrarySession,
} from "./library.service";
import {
  type CreateBatchFile,
  type CreateBatchRequest,
  type IngestAccepted,
  LIBRARY_ASSET_ID_PATTERN,
  LIBRARY_MIMES,
  type LibraryBatch,
  SHA256_PATTERN,
} from "./library.types";

const MAX_BATCH_FILES = 30;

function sanitizeFile(file: CreateBatchFile): CreateBatchFile {
  if (
    typeof file?.clientId !== "string" ||
    file.clientId.length === 0 ||
    file.clientId.length > 64 ||
    typeof file.fileName !== "string" ||
    !(LIBRARY_MIMES as readonly string[]).includes(file.mime) ||
    typeof file.bytes !== "number" ||
    !Number.isInteger(file.bytes) ||
    file.bytes < 1 ||
    typeof file.sha256 !== "string" ||
    !SHA256_PATTERN.test(file.sha256) ||
    (file.slot !== "photo" && file.slot !== "logo")
  ) {
    throw new ActionError("VALIDATION_ERROR");
  }
  const fileName = file.fileName.trim().slice(0, 255) || "image";
  return {
    clientId: file.clientId,
    fileName,
    mime: file.mime,
    bytes: file.bytes,
    sha256: file.sha256,
    slot: file.slot,
  };
}

/**
 * Declare an upload batch (research R1 step 1). The api checks sizes, types,
 * caps and identical files before any bytes move.
 */
export async function createLibraryBatch(
  input: CreateBatchRequest,
): Promise<ActionResult<LibraryBatch>> {
  return withActionResult(async () => {
    await requireLibrarySession();
    const files = Array.isArray(input?.files) ? input.files : [];
    if (files.length === 0) throw new ActionError("VALIDATION_ERROR");
    if (files.length > MAX_BATCH_FILES) {
      throw new ActionError("LIBRARY_BATCH_TOO_LARGE", undefined, {
        max: MAX_BATCH_FILES,
      });
    }
    const body: CreateBatchRequest = { files: files.map(sanitizeFile) };
    if (input.retakeOf !== undefined && input.retakeOf !== null) {
      if (
        typeof input.retakeOf !== "string" ||
        !LIBRARY_ASSET_ID_PATTERN.test(input.retakeOf) ||
        body.files.length !== 1
      ) {
        throw new ActionError("VALIDATION_ERROR");
      }
      body.retakeOf = input.retakeOf;
    }
    return apiJson<LibraryBatch>("/api/v1/library/batches", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  });
}

/** Close the batch and start the `library_ingest` run (research R1 step 3). */
export async function commitLibraryBatch(
  batchId: string,
): Promise<ActionResult<IngestAccepted>> {
  return withActionResult(async () => {
    await requireLibrarySession();
    assertBatchId(batchId);
    const accepted = await apiJson<IngestAccepted>(
      `/api/v1/library/batches/${batchId}/commit`,
      { method: "POST" },
    );
    revalidatePath("/app/library", "layout");
    return accepted;
  });
}

/** Start a single-asset ingest run for a failed or recategorized asset (FR-024). */
export async function reingestLibraryAsset(
  assetId: string,
): Promise<ActionResult<IngestAccepted>> {
  return withActionResult(async () => {
    await requireLibrarySession();
    assertAssetId(assetId);
    const accepted = await apiJson<IngestAccepted>(
      `/api/v1/library/assets/${assetId}/reingest`,
      { method: "POST" },
    );
    revalidatePath("/app/library", "layout");
    return accepted;
  });
}
