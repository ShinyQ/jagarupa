"use client";

export type ThreadFile = {
  id: string;
  filename: string;
  contentType: string;
  sizeBytes: number;
  uploadedAt: string;
};

export type ThreadFileUploadStatus =
  "uploading" | "processing" | "ready" | "failed";

export type ThreadFileItem = ThreadFile & {
  localId: string;
  status: ThreadFileUploadStatus;
  error?: string;
};

const THREAD_FILES_EVENT = "chat:thread-files-changed";
const threadFileState = new Map<string, ThreadFileItem[]>();
const inFlightUploads = new Map<string, Promise<ThreadFile>>();
const hiddenThreadFileIds = new Map<string, Set<string>>();

function emitThreadFilesChanged(threadId: string): void {
  if (typeof window === "undefined") return;
  window.dispatchEvent(
    new CustomEvent(THREAD_FILES_EVENT, { detail: { threadId } }),
  );
}

function readThreadFileState(threadId: string): ThreadFileItem[] {
  return threadFileState.get(threadId)?.slice() ?? [];
}

function readHiddenThreadFileIds(threadId: string): Set<string> {
  return hiddenThreadFileIds.get(threadId) ?? new Set<string>();
}

function markHiddenThreadFileIds(
  threadId: string,
  ids: Array<string | undefined>,
): void {
  const next = new Set(readHiddenThreadFileIds(threadId));
  for (const id of ids) {
    if (id) next.add(id);
  }
  if (next.size > 0) {
    hiddenThreadFileIds.set(threadId, next);
  }
}

function clearHiddenThreadFileIds(
  threadId: string,
  ids: Array<string | undefined>,
): void {
  const next = new Set(readHiddenThreadFileIds(threadId));
  for (const id of ids) {
    if (id) next.delete(id);
  }
  if (next.size === 0) {
    hiddenThreadFileIds.delete(threadId);
    return;
  }
  hiddenThreadFileIds.set(threadId, next);
}

function isHiddenThreadFileItem(
  threadId: string,
  item: Pick<ThreadFileItem, "id" | "localId">,
): boolean {
  const hiddenIds = readHiddenThreadFileIds(threadId);
  return hiddenIds.has(item.id) || hiddenIds.has(item.localId);
}

async function deleteThreadFileRemote(
  threadId: string,
  fileId: string,
): Promise<void> {
  const res = await fetch(
    `/api/v1/threads/${encodeURIComponent(threadId)}/files/${encodeURIComponent(fileId)}`,
    { method: "DELETE" },
  );
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
}

function writeThreadFileState(
  threadId: string,
  items: ThreadFileItem[],
  emitEvent = true,
): void {
  threadFileState.set(threadId, items);
  if (emitEvent) {
    emitThreadFilesChanged(threadId);
  }
}

function upsertThreadFileItem(threadId: string, item: ThreadFileItem): void {
  if (isHiddenThreadFileItem(threadId, item)) {
    return;
  }
  const items = readThreadFileState(threadId);
  const next = items.filter((current) => current.localId !== item.localId);
  next.push(item);
  writeThreadFileState(threadId, next);
}

function mergeServerFiles(
  threadId: string,
  remoteFiles: ThreadFile[],
): ThreadFileItem[] {
  const existing = readThreadFileState(threadId);
  const hiddenIds = readHiddenThreadFileIds(threadId);
  const pending = existing.filter(
    (item) => item.status === "uploading" || item.status === "processing",
  );
  const merged = [
    ...pending,
    ...remoteFiles
      .filter((file) => !hiddenIds.has(file.id))
      .map<ThreadFileItem>((file) => {
        const existingItem = existing.find((item) => item.id === file.id);
        return {
          ...file,
          localId: existingItem?.localId ?? file.id,
          status: "ready",
          error: undefined,
        };
      }),
  ];
  // Refreshing from the server should not re-emit the same change event,
  // otherwise subscribers that call listThreadFiles() create a fetch loop.
  writeThreadFileState(threadId, merged, false);
  return merged;
}

export function subscribeThreadFiles(
  threadId: string,
  handler: () => void,
): () => void {
  if (typeof window === "undefined") return () => undefined;
  const listener = (event: Event) => {
    const detail = (event as CustomEvent<{ threadId?: string }>).detail;
    if (!detail?.threadId || detail.threadId === threadId) {
      handler();
    }
  };
  window.addEventListener(THREAD_FILES_EVENT, listener as EventListener);
  return () => {
    window.removeEventListener(THREAD_FILES_EVENT, listener as EventListener);
  };
}

export function getThreadFileItems(threadId: string): ThreadFileItem[] {
  return readThreadFileState(threadId);
}

export async function listThreadFiles(
  threadId: string,
): Promise<ThreadFileItem[]> {
  const res = await fetch(
    `/api/v1/threads/${encodeURIComponent(threadId)}/files`,
    {
      cache: "no-store",
    },
  );
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  return mergeServerFiles(threadId, (await res.json()) as ThreadFile[]);
}

export function beginThreadFileUpload(
  threadId: string,
  localId: string,
  file: File,
): Promise<ThreadFile> {
  const existing = inFlightUploads.get(localId);
  if (existing) return existing;

  const pendingItem: ThreadFileItem = {
    id: localId,
    localId,
    filename: file.name,
    contentType: file.type || "application/octet-stream",
    sizeBytes: file.size,
    uploadedAt: new Date().toISOString(),
    status: "uploading",
  };
  upsertThreadFileItem(threadId, pendingItem);

  const uploadPromise = (async () => {
    try {
      upsertThreadFileItem(threadId, { ...pendingItem, status: "processing" });

      const formData = new FormData();
      formData.append("file", file);

      const res = await fetch(
        `/api/v1/threads/${encodeURIComponent(threadId)}/files`,
        {
          method: "POST",
          body: formData,
        },
      );
      if (!res.ok) {
        const text = await res.text().catch(() => "Upload failed");
        throw new Error(text || `HTTP ${res.status}`);
      }

      const uploaded = (await res.json()) as ThreadFile;
      upsertThreadFileItem(threadId, {
        ...uploaded,
        localId,
        status: "ready",
      });
      return uploaded;
    } catch (error) {
      upsertThreadFileItem(threadId, {
        ...pendingItem,
        status: "failed",
        error: error instanceof Error ? error.message : "Upload failed",
      });
      throw error;
    } finally {
      inFlightUploads.delete(localId);
    }
  })();

  inFlightUploads.set(localId, uploadPromise);
  return uploadPromise;
}

export async function waitForThreadFileReady(
  threadId: string,
  localId: string,
): Promise<ThreadFile> {
  const pending = inFlightUploads.get(localId);
  if (pending) return pending;

  const item = readThreadFileState(threadId).find(
    (current) => current.localId === localId,
  );
  if (!item) {
    throw new Error("Upload was not started for this file.");
  }
  if (item.status === "failed") {
    throw new Error(item.error || "Upload failed");
  }
  return {
    id: item.id,
    filename: item.filename,
    contentType: item.contentType,
    sizeBytes: item.sizeBytes,
    uploadedAt: item.uploadedAt,
  };
}

export async function deleteThreadFile(
  threadId: string,
  fileId: string,
): Promise<void> {
  writeThreadFileState(
    threadId,
    readThreadFileState(threadId).filter(
      (item) => item.id !== fileId && item.localId !== fileId,
    ),
  );
  await deleteThreadFileRemote(threadId, fileId);
  emitThreadFilesChanged(threadId);
}

export async function removeThreadFileAttachment(
  threadId: string,
  localId: string,
): Promise<void> {
  const item = readThreadFileState(threadId).find(
    (current) => current.localId === localId || current.id === localId,
  );
  markHiddenThreadFileIds(threadId, [localId, item?.id]);
  writeThreadFileState(
    threadId,
    readThreadFileState(threadId).filter(
      (current) => current.localId !== localId && current.id !== localId,
    ),
  );

  const upload = inFlightUploads.get(localId);
  let uploadedId: string | undefined;

  try {
    if (upload) {
      const uploaded = await upload;
      uploadedId = uploaded.id;
      markHiddenThreadFileIds(threadId, [uploadedId]);
      await deleteThreadFileRemote(threadId, uploaded.id);
      return;
    }

    if (item) {
      uploadedId = item.id;
      await deleteThreadFileRemote(threadId, item.id);
    }
  } finally {
    clearHiddenThreadFileIds(threadId, [localId, item?.id, uploadedId]);
  }
}
