/**
 * Browser upload queue for declared library files (FR-004, research R1 step 2):
 * XHR `PUT` to the BFF Route Handler for progress events, 2 transfers in
 * parallel, 3 automatic retries with backoff, then manual retry.
 */

export const UPLOAD_CONCURRENCY = 2;
export const UPLOAD_MAX_RETRIES = 3;
const BACKOFF_MS = [1_000, 3_000, 7_000];
const XHR_TIMEOUT_MS = 90_000;

export type UploadTask = {
  id: string;
  batchId: string;
  assetId: string;
  blob: Blob;
  mime: string;
};

export type UploadTaskState = "queued" | "uploading" | "uploaded" | "failed";

export type UploadCallbacks = {
  onProgress: (id: string, fraction: number) => void;
  onState: (id: string, state: UploadTaskState, errorCode?: string) => void;
  /** Fired whenever no task is queued or uploading. */
  onIdle?: () => void;
};

type Entry = {
  task: UploadTask;
  state: UploadTaskState;
  attempts: number;
  xhr: XMLHttpRequest | null;
  timer: ReturnType<typeof setTimeout> | null;
};

type Outcome = { ok: true } | { ok: false; retryable: boolean; code: string };

export function uploadUrl(batchId: string, assetId: string): string {
  return `/api/v1/library/batches/${encodeURIComponent(batchId)}/files/${encodeURIComponent(assetId)}`;
}

function errorCode(xhr: XMLHttpRequest): string {
  try {
    const body = JSON.parse(xhr.responseText) as { error?: { code?: unknown } };
    if (typeof body?.error?.code === "string") return body.error.code;
  } catch {
    // Not JSON: fall through.
  }
  return "INTERNAL_ERROR";
}

export class UploadQueue {
  private readonly entries = new Map<string, Entry>();
  private readonly callbacks: UploadCallbacks;
  private active = 0;
  private disposed = false;

  constructor(callbacks: UploadCallbacks) {
    this.callbacks = callbacks;
  }

  add(tasks: UploadTask[]): void {
    for (const task of tasks) {
      if (this.entries.has(task.id)) continue;
      this.entries.set(task.id, {
        task,
        state: "queued",
        attempts: 0,
        xhr: null,
        timer: null,
      });
      this.callbacks.onState(task.id, "queued");
    }
    this.pump();
  }

  /** Manual retry after the automatic retries ran out. */
  retry(id: string): void {
    const entry = this.entries.get(id);
    if (!entry || entry.state !== "failed") return;
    entry.state = "queued";
    entry.attempts = 0;
    this.callbacks.onState(id, "queued");
    this.pump();
  }

  retryAllFailed(): void {
    for (const [id, entry] of this.entries) {
      if (entry.state === "failed") this.retry(id);
    }
  }

  /** True while any transfer is queued, waiting for a retry or in flight. */
  get pending(): boolean {
    for (const entry of this.entries.values()) {
      if (entry.state === "queued" || entry.state === "uploading") return true;
    }
    return false;
  }

  dispose(): void {
    this.disposed = true;
    for (const entry of this.entries.values()) {
      if (entry.timer) clearTimeout(entry.timer);
      entry.xhr?.abort();
    }
    this.entries.clear();
  }

  private pump(): void {
    if (this.disposed) return;
    for (const entry of this.entries.values()) {
      if (this.active >= UPLOAD_CONCURRENCY) break;
      if (entry.state !== "queued" || entry.timer) continue;
      void this.run(entry);
    }
    if (!this.pending) this.callbacks.onIdle?.();
  }

  private async run(entry: Entry): Promise<void> {
    this.active += 1;
    entry.state = "uploading";
    entry.attempts += 1;
    this.callbacks.onState(entry.task.id, "uploading");
    const outcome = await this.send(entry);
    this.active -= 1;
    if (this.disposed) return;

    if (outcome.ok) {
      entry.state = "uploaded";
      this.callbacks.onProgress(entry.task.id, 1);
      this.callbacks.onState(entry.task.id, "uploaded");
    } else if (outcome.retryable && entry.attempts <= UPLOAD_MAX_RETRIES) {
      entry.state = "queued";
      const delay = BACKOFF_MS[Math.min(entry.attempts - 1, BACKOFF_MS.length - 1)];
      entry.timer = setTimeout(() => {
        entry.timer = null;
        this.pump();
      }, delay);
    } else {
      entry.state = "failed";
      this.callbacks.onState(entry.task.id, "failed", outcome.code);
    }
    this.pump();
  }

  private send(entry: Entry): Promise<Outcome> {
    const { task } = entry;
    return new Promise((resolve) => {
      const xhr = new XMLHttpRequest();
      entry.xhr = xhr;
      xhr.open("PUT", uploadUrl(task.batchId, task.assetId));
      xhr.setRequestHeader("Content-Type", task.mime);
      xhr.timeout = XHR_TIMEOUT_MS;
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && event.total > 0) {
          // Keep the last few percent for the server answer.
          this.callbacks.onProgress(task.id, Math.min(0.98, event.loaded / event.total));
        }
      };
      xhr.onload = () => {
        entry.xhr = null;
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve({ ok: true });
          return;
        }
        const retryable =
          xhr.status >= 500 || xhr.status === 408 || xhr.status === 429;
        resolve({ ok: false, retryable, code: errorCode(xhr) });
      };
      const networkFailure = () => {
        entry.xhr = null;
        resolve({ ok: false, retryable: true, code: "NETWORK" });
      };
      xhr.onerror = networkFailure;
      xhr.ontimeout = networkFailure;
      xhr.onabort = () => {
        entry.xhr = null;
        resolve({ ok: false, retryable: false, code: "ABORTED" });
      };
      this.callbacks.onProgress(task.id, 0);
      xhr.send(task.blob);
    });
  }
}
