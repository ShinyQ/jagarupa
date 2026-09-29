"use client";

import { getThreadStoreScope } from "./thread-store";

/**
 * Durable write outbox for chat server-sync.
 *
 * Previously message/thread/delete syncs were fire-and-forget: a failure was
 * logged to the console and the write was lost. This queues failed writes to
 * localStorage (scoped per user) and replays them on reconnect / interval, so
 * an offline hiccup no longer silently drops data.
 *
 * All ops are idempotent on the backend (message + thread upserts are keyed by
 * stable ids; delete tolerates 404), so replaying — even across tabs — is safe.
 */

export type OutboxInput =
  | { kind: "message"; threadId: string; messageId: string; body: unknown }
  | { kind: "thread"; threadId: string; body: unknown }
  | { kind: "delete"; threadId: string };

type OutboxOp = OutboxInput & { key: string; attempts: number };

const MAX_ATTEMPTS = 8;
const FLUSH_INTERVAL_MS = 30_000;
const STATUS_EVENT = "chat:sync-status";

let syncing = false;

function isBrowser(): boolean {
  return typeof window !== "undefined" && !!window.localStorage;
}

function outboxKey(): string {
  return `chat:${getThreadStoreScope()}:outbox`;
}

function read(): OutboxOp[] {
  if (!isBrowser()) return [];
  try {
    const raw = window.localStorage.getItem(outboxKey());
    return raw ? (JSON.parse(raw) as OutboxOp[]) : [];
  } catch {
    return [];
  }
}

function write(ops: OutboxOp[]): void {
  if (!isBrowser()) return;
  try {
    window.localStorage.setItem(outboxKey(), JSON.stringify(ops));
  } catch {
    // quota / serialization — best effort
  }
  emitStatus();
}

function emitStatus(): void {
  if (isBrowser()) window.dispatchEvent(new CustomEvent(STATUS_EVENT));
}

function opKeyFor(op: OutboxInput): string {
  switch (op.kind) {
    case "message":
      return `msg:${op.threadId}:${op.messageId}`;
    case "thread":
      return `thr:${op.threadId}`;
    case "delete":
      return `del:${op.threadId}`;
  }
}

export function isOnline(): boolean {
  return !isBrowser() || window.navigator.onLine;
}

export function isSyncing(): boolean {
  return syncing;
}

export function getPendingCount(): number {
  return read().length;
}

/** Add (or replace) an op in the queue. */
export function enqueue(op: OutboxInput): void {
  const key = opKeyFor(op);
  let ops = read().filter((o) => o.key !== key);
  if (op.kind === "delete") {
    // A delete supersedes any queued upserts for the same thread.
    ops = ops.filter((o) => o.threadId !== op.threadId);
  }
  ops.push({ ...op, key, attempts: 0 });
  write(ops);
}

async function runOp(op: OutboxInput): Promise<void> {
  if (op.kind === "delete") {
    const res = await fetch(
      `/api/v1/threads/${encodeURIComponent(op.threadId)}`,
      {
        method: "DELETE",
      },
    );
    if (!res.ok && res.status !== 404) throw new Error(`delete ${res.status}`);
    return;
  }
  const path =
    op.kind === "message"
      ? `/api/v1/threads/${encodeURIComponent(op.threadId)}`
      : "/api/v1/threads";
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(op.body),
  });
  if (!res.ok) throw new Error(`${op.kind} ${res.status}`);
}

/** Try the write immediately; queue it for retry if it fails. */
export function sendOrQueue(op: OutboxInput): void {
  runOp(op).catch(() => enqueue(op));
}

/** Replay all queued ops. No-op when offline or already syncing. */
export async function flush(): Promise<void> {
  if (syncing || !isOnline()) return;
  const ops = read();
  if (ops.length === 0) return;

  syncing = true;
  emitStatus();
  const remaining: OutboxOp[] = [];
  for (const op of ops) {
    try {
      await runOp(op);
    } catch {
      if (op.attempts + 1 < MAX_ATTEMPTS) {
        remaining.push({ ...op, attempts: op.attempts + 1 });
      }
      // else: give up on this op to avoid an unbounded queue.
    }
  }
  syncing = false;
  write(remaining);
}

/**
 * Start replaying the outbox on reconnect + on an interval. Returns a cleanup
 * function. Safe to call once from the chat provider.
 */
export function startOutboxFlusher(): () => void {
  if (!isBrowser()) return () => {};
  const onOnline = () => void flush();
  window.addEventListener("online", onOnline);
  const interval = window.setInterval(() => void flush(), FLUSH_INTERVAL_MS);
  void flush();
  return () => {
    window.removeEventListener("online", onOnline);
    window.clearInterval(interval);
  };
}

/** Subscribe to status changes (pending count, online/offline, syncing). */
export function subscribeSyncStatus(cb: () => void): () => void {
  if (!isBrowser()) return () => {};
  window.addEventListener(STATUS_EVENT, cb);
  window.addEventListener("online", cb);
  window.addEventListener("offline", cb);
  return () => {
    window.removeEventListener(STATUS_EVENT, cb);
    window.removeEventListener("online", cb);
    window.removeEventListener("offline", cb);
  };
}
