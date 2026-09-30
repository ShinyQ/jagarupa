"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import type { ActionErrorPayload } from "@/lib/actions/action-result";
import {
  commitLibraryBatch,
  createLibraryBatch,
  reingestLibraryAsset,
} from "@/lib/actions/library/batches.actions";
import type {
  AssetProcessedData,
  CreateBatchFile,
  LibraryMime,
  UploadSlot,
} from "@/lib/actions/library/library.types";
import {
  type ProgressData,
  TERMINAL_EVENT_TYPES,
  type TerminalData,
} from "@/lib/actions/runs/runs.types";
import type { UploadQueue } from "@/lib/library/upload-queue";

import type { RunEventsState, RunStreamStatus } from "./use-run-events";

export const MAX_BATCH_FILES = 30;

export type UploadStage =
  | "idle"
  | "declaring"
  | "uploading"
  | "attention"
  | "committing"
  | "processing"
  | "done";

export type UploadItemPhase =
  | "preparing"
  | "ready"
  | "rejected"
  | "exists"
  | "queued"
  | "uploading"
  | "uploaded"
  | "upload_failed"
  | "processing"
  | "processed";

export type UploadItem = {
  clientId: string;
  fileName: string;
  slot: UploadSlot;
  /** Local object URL of the prepared image (null for undecodable files). */
  previewUrl: string | null;
  phase: UploadItemPhase;
  /** Upload progress 0..1. */
  progress: number;
  assetId?: string;
  /** Set when the same bytes already exist in the library ("sudah ada di pustaka"). */
  existingAssetId?: string;
  /** Rejection or failure code, rendered as `errors.<code>` when known. */
  errorCode?: string;
  /** Last `library.asset_processed` data for this asset. */
  result?: AssetProcessedData;
};

type Prepared = {
  blob: Blob;
  mime: LibraryMime;
  fileName: string;
  sha256: string;
};

export type LibraryUploadState = {
  items: UploadItem[];
  stage: UploadStage;
  error: ActionErrorPayload | null;
  /** Files dropped because the batch already holds 30 (edge case "more than 30"). */
  overflow: number;
  runId: string | null;
  streamStatus: RunStreamStatus;
  processed: number;
  total: number;
  lastProgress: ProgressData | null;
  terminal: TerminalData | null;
  preparing: boolean;
  busy: boolean;
  /** Reingest runs started from failed cards, to be followed with `RunEventsBridge`. */
  reingestRunIds: string[];
  /**
   * Feed for the batch run stream: render `BatchRunFollower` (which calls
   * `useRunEvents`) for `runId` and pass this callback, so the stream code
   * only loads once a run exists.
   */
  onRunState: (state: RunEventsState) => void;
  addFiles: (files: FileList | File[], slot: UploadSlot) => void;
  removeItem: (clientId: string) => void;
  start: () => Promise<void>;
  retryUpload: (clientId: string) => void;
  retryAllFailed: () => void;
  commitNow: () => Promise<void>;
  reingest: (assetId: string) => Promise<ActionErrorPayload | null>;
  applyProcessed: (data: AssetProcessedData) => void;
};

let clientCounter = 0;
function nextClientId(): string {
  clientCounter += 1;
  return `c${Date.now().toString(36)}${clientCounter.toString(36)}`;
}

const TRANSFER_STAGES: readonly UploadStage[] = [
  "declaring",
  "uploading",
  "attention",
  "committing",
];

/**
 * Library upload flow (T027): select, downscale, hash, declare the batch,
 * upload the `upload` items through the BFF, commit, then follow the ingest
 * run with `useRunEvents` (through `BatchRunFollower`, fed back with
 * `onRunState`). Guards against leaving while transfers are pending.
 */
export function useLibraryUpload({
  retakeOf,
}: { retakeOf?: string | null } = {}): LibraryUploadState {
  const maxFiles = retakeOf ? 1 : MAX_BATCH_FILES;
  const [items, setItems] = useState<UploadItem[]>([]);
  const [stage, setStage] = useState<UploadStage>("idle");
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [overflow, setOverflow] = useState(0);
  const [runId, setRunId] = useState<string | null>(null);
  const [total, setTotal] = useState(0);
  const [extraResults, setExtraResults] = useState<
    Record<string, AssetProcessedData>
  >({});
  const [reingesting, setReingesting] = useState<string[]>([]);
  const [reingestRunIds, setReingestRunIds] = useState<string[]>([]);

  const preparedRef = useRef(new Map<string, Prepared>());
  const itemsRef = useRef<UploadItem[]>([]);
  const batchIdRef = useRef<string | null>(null);
  const stageRef = useRef<UploadStage>("idle");
  const queueRef = useRef<UploadQueue | null>(null);
  /** Upload failures tracked synchronously (item state updates are batched). */
  const failedRef = useRef(new Set<string>());
  const prepareChain = useRef<Promise<void>>(Promise.resolve());

  const [run, setRun] = useState<RunEventsState>({
    events: [],
    lastSeq: 0,
    status: "connecting",
    errorCode: null,
  });
  const onRunState = useCallback((state: RunEventsState) => setRun(state), []);

  const update = useCallback(
    (clientId: string, patch: Partial<UploadItem>) => {
      setItems((current) => {
        const next = current.map((item) =>
          item.clientId === clientId ? { ...item, ...patch } : item,
        );
        itemsRef.current = next;
        return next;
      });
    },
    [],
  );

  const setStageBoth = useCallback((value: UploadStage) => {
    stageRef.current = value;
    setStage(value);
  }, []);

  // Revoke preview URLs and stop transfers when the screen goes away.
  useEffect(() => {
    return () => {
      queueRef.current?.dispose();
      for (const item of itemsRef.current) {
        if (item.previewUrl) URL.revokeObjectURL(item.previewUrl);
      }
    };
  }, []);

  const preparing = items.some((item) => item.phase === "preparing");
  const guard = preparing || TRANSFER_STAGES.includes(stage);

  useEffect(() => {
    if (!guard) return;
    const onBeforeUnload = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      // Legacy browsers need a return value to show the prompt.
      event.returnValue = "";
    };
    window.addEventListener("beforeunload", onBeforeUnload);
    return () => window.removeEventListener("beforeunload", onBeforeUnload);
  }, [guard]);

  const addFiles = useCallback(
    (list: FileList | File[], slot: UploadSlot) => {
      if (stageRef.current !== "idle") return;
      const files = Array.from(list);
      if (files.length === 0) return;
      const kept = retakeOf ? [] : itemsRef.current;
      if (retakeOf) {
        for (const item of itemsRef.current) {
          if (item.previewUrl) URL.revokeObjectURL(item.previewUrl);
          preparedRef.current.delete(item.clientId);
        }
      }
      const room = Math.max(0, maxFiles - kept.length);
      const accepted = files.slice(0, room);
      setOverflow(files.length - accepted.length);
      const fresh: UploadItem[] = accepted.map((file) => ({
        clientId: nextClientId(),
        fileName: file.name || "image",
        slot,
        previewUrl: null,
        phase: "preparing",
        progress: 0,
      }));
      const next = [...kept, ...fresh];
      itemsRef.current = next;
      setItems(next);

      // One file at a time keeps memory low on mid-range phones.
      accepted.forEach((file, index) => {
        const clientId = fresh[index].clientId;
        prepareChain.current = prepareChain.current.then(async () => {
          if (!itemsRef.current.some((i) => i.clientId === clientId)) return;
          // Loaded on first selection to keep the upload screen light.
          const [{ PrepareError, prepareImage }, { sha256Hex }] =
            await Promise.all([
              import("@/lib/library/downscale"),
              import("@/lib/library/hash"),
            ]);
          try {
            const image = await prepareImage(file);
            const sha256 = await sha256Hex(image.blob);
            preparedRef.current.set(clientId, {
              blob: image.blob,
              mime: image.mime,
              fileName: image.fileName,
              sha256,
            });
            update(clientId, {
              phase: "ready",
              previewUrl: image.downscaled
                ? URL.createObjectURL(image.blob)
                : null,
            });
          } catch (cause) {
            update(clientId, {
              phase: "rejected",
              errorCode:
                cause instanceof PrepareError ? cause.code : "LIBRARY_UNSUPPORTED_TYPE",
            });
          }
        });
      });
    },
    [maxFiles, retakeOf, update],
  );

  const removeItem = useCallback((clientId: string) => {
    if (stageRef.current !== "idle") return;
    setItems((current) => {
      const target = current.find((item) => item.clientId === clientId);
      if (target?.previewUrl) URL.revokeObjectURL(target.previewUrl);
      preparedRef.current.delete(clientId);
      const next = current.filter((item) => item.clientId !== clientId);
      itemsRef.current = next;
      return next;
    });
  }, []);

  const commitNow = useCallback(async () => {
    const batchId = batchIdRef.current;
    if (!batchId || stageRef.current === "committing") return;
    setError(null);
    setStageBoth("committing");
    const result = await commitLibraryBatch(batchId);
    if (!result.ok) {
      setError(result.error);
      setStageBoth("attention");
      return;
    }
    const committed = new Set(result.data.assetIds);
    setTotal(result.data.assetIds.length);
    setItems((current) => {
      const next = current.map((item) =>
        item.assetId && committed.has(item.assetId) && item.phase === "uploaded"
          ? { ...item, phase: "processing" as const }
          : item,
      );
      itemsRef.current = next;
      return next;
    });
    setRunId(result.data.runId);
    setStageBoth(result.data.assetIds.length > 0 ? "processing" : "done");
  }, [setStageBoth]);

  const onQueueIdle = useCallback(() => {
    if (stageRef.current !== "uploading") return;
    if (failedRef.current.size > 0) {
      setStageBoth("attention");
      return;
    }
    void commitNow();
  }, [commitNow, setStageBoth]);

  const byAsset = useCallback((assetId: string) => {
    return itemsRef.current.find((item) => item.assetId === assetId)?.clientId;
  }, []);

  const start = useCallback(async () => {
    if (stageRef.current !== "idle") return;
    const ready = itemsRef.current.filter((item) => item.phase === "ready");
    if (ready.length === 0) return;
    setError(null);
    setStageBoth("declaring");

    const files: CreateBatchFile[] = [];
    for (const item of ready) {
      const prepared = preparedRef.current.get(item.clientId);
      if (!prepared) continue;
      files.push({
        clientId: item.clientId,
        fileName: prepared.fileName,
        mime: prepared.mime,
        bytes: prepared.blob.size,
        sha256: prepared.sha256,
        slot: item.slot,
      });
    }
    const result = await createLibraryBatch({
      files,
      ...(retakeOf ? { retakeOf } : {}),
    });
    if (!result.ok) {
      setError(result.error);
      setStageBoth("idle");
      return;
    }

    const batch = result.data;
    batchIdRef.current = batch.batchId;
    const answers = new Map(batch.items.map((entry) => [entry.clientId, entry]));
    const next = itemsRef.current.map((item): UploadItem => {
      const answer = answers.get(item.clientId);
      if (!answer) return item;
      if (answer.action === "upload" && answer.assetId) {
        return { ...item, phase: "queued", assetId: answer.assetId };
      }
      if (answer.action === "exists") {
        return {
          ...item,
          phase: "exists",
          existingAssetId: answer.existingAssetId ?? undefined,
        };
      }
      return {
        ...item,
        phase: "rejected",
        errorCode: answer.reasonCode ?? "VALIDATION_ERROR",
      };
    });
    itemsRef.current = next;
    setItems(next);

    const tasks = next.flatMap((item) => {
      const prepared = preparedRef.current.get(item.clientId);
      return item.phase === "queued" && item.assetId && prepared
        ? [
            {
              id: item.clientId,
              batchId: batch.batchId,
              assetId: item.assetId,
              blob: prepared.blob,
              mime: prepared.mime,
            },
          ]
        : [];
    });
    if (tasks.length === 0) {
      setStageBoth("done");
      return;
    }

    setStageBoth("uploading");
    const { UploadQueue } = await import("@/lib/library/upload-queue");
    queueRef.current?.dispose();
    queueRef.current = new UploadQueue({
      onProgress: (id, fraction) => update(id, { progress: fraction }),
      onState: (id, state, code) => {
        if (state === "failed") failedRef.current.add(id);
        else failedRef.current.delete(id);
        if (state === "uploaded") {
          update(id, { phase: "uploaded", progress: 1, errorCode: undefined });
        } else if (state === "failed") {
          update(id, { phase: "upload_failed", errorCode: code });
        } else {
          update(id, { phase: state, errorCode: undefined });
        }
      },
      onIdle: () => queueMicrotask(onQueueIdle),
    });
    queueRef.current.add(tasks);
  }, [onQueueIdle, retakeOf, setStageBoth, update]);

  const retryUpload = useCallback(
    (clientId: string) => {
      if (stageRef.current !== "attention") return;
      setStageBoth("uploading");
      queueRef.current?.retry(clientId);
    },
    [setStageBoth],
  );

  const retryAllFailed = useCallback(() => {
    if (stageRef.current !== "attention") return;
    setStageBoth("uploading");
    queueRef.current?.retryAllFailed();
  }, [setStageBoth]);

  const applyProcessed = useCallback((data: AssetProcessedData) => {
    setExtraResults((current) => ({ ...current, [data.assetId]: data }));
    setReingesting((current) => current.filter((id) => id !== data.assetId));
  }, []);

  const reingest = useCallback(
    async (assetId: string): Promise<ActionErrorPayload | null> => {
      const result = await reingestLibraryAsset(assetId);
      if (!result.ok) return result.error;
      setReingesting((current) => [...new Set([...current, assetId])]);
      setExtraResults((current) => {
        const next = { ...current };
        delete next[assetId];
        return next;
      });
      setReingestRunIds((current) => [...current, result.data.runId]);
      const clientId = byAsset(assetId);
      if (clientId) update(clientId, { phase: "processing", result: undefined });
      return null;
    },
    [byAsset, update],
  );

  const batchResults = useMemo(() => {
    const results = new Map<string, AssetProcessedData>();
    for (const event of run.events) {
      if (event.type !== "library.asset_processed") continue;
      const data = event.data as unknown as AssetProcessedData;
      if (typeof data?.assetId === "string") results.set(data.assetId, data);
    }
    return results;
  }, [run.events]);

  const lastProgress = useMemo(() => {
    const event = [...run.events].reverse().find((e) => e.type === "run.progress");
    return (event?.data as ProgressData | undefined) ?? null;
  }, [run.events]);

  const terminal = useMemo(() => {
    const event = run.events.find((e) => TERMINAL_EVENT_TYPES.includes(e.type));
    return (event?.data as TerminalData | undefined) ?? null;
  }, [run.events]);

  const view = useMemo(
    () =>
      items.map((item): UploadItem => {
        if (!item.assetId) return item;
        if (reingesting.includes(item.assetId)) {
          return { ...item, phase: "processing", result: undefined };
        }
        const result = extraResults[item.assetId] ?? batchResults.get(item.assetId);
        if (result) return { ...item, phase: "processed", result };
        if (terminal && item.phase === "processing") {
          return { ...item, phase: "processed" };
        }
        return item;
      }),
    [items, reingesting, extraResults, batchResults, terminal],
  );

  const processed = view.filter(
    (item) => item.phase === "processed" && item.assetId,
  ).length;
  const effectiveStage: UploadStage =
    stage === "processing" && terminal ? "done" : stage;

  return {
    items: view,
    stage: effectiveStage,
    error,
    overflow,
    runId,
    streamStatus: run.status,
    processed: Math.min(processed, total || processed),
    total,
    lastProgress,
    terminal,
    preparing,
    busy: preparing || effectiveStage !== "idle",
    reingestRunIds,
    onRunState,
    addFiles,
    removeItem,
    start,
    retryUpload,
    retryAllFailed,
    commitNow,
    reingest,
    applyProcessed,
  };
}
