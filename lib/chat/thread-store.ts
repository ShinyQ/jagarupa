"use client";

import type {
  ExportedMessageRepository,
  ExportedMessageRepositoryItem,
} from "@assistant-ui/react";

import {
  sanitizeMessageItem,
  sanitizeMessageRepository,
} from "./thread-sanitizer";

/**
 * localStorage-backed chat thread store.
 *
 * Data model (scoped per authenticated user):
 *   chat:{user}:index            -> ThreadMeta[] (newest first)
 *   chat:{user}:thread:{id}      -> ExportedMessageRepository
 *   chat:{user}:thread-cache:{id} -> { cachedAt } cache-freshness metadata
 */

const KEY_PREFIX = "chat";
const INDEX_SUFFIX = "index";
const THREAD_PREFIX = "thread:";
const THREAD_CACHE_META_PREFIX = "thread-cache:";
const MAX_TITLE_LEN = 60;

let activeUserScope = "anonymous";

export type ThreadMeta = {
  id: string;
  title: string;
  createdAt: number;
  updatedAt: number;
  isPinned?: boolean;
  pinnedAt?: number;
};

function isBrowser() {
  return typeof window !== "undefined" && !!window.localStorage;
}

function readJSON<T>(key: string, fallback: T): T {
  if (!isBrowser()) return fallback;
  try {
    const raw = window.localStorage.getItem(key);
    if (!raw) return fallback;
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

function writeJSON(key: string, value: unknown): void {
  if (!isBrowser()) return;
  try {
    window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // quota or serialization error — silently drop
  }
}

function scopedKey(...parts: string[]): string {
  return [KEY_PREFIX, activeUserScope, ...parts].join(":");
}

/**
 * Set the active user scope for all subsequent reads/writes. Isolates threads
 * per signed-in user so they never leak across accounts on a shared browser.
 */
export function setThreadStoreScope(
  userScope: string | null | undefined,
): void {
  activeUserScope = userScope?.trim() || "anonymous";
}

export function getThreadStoreScope(): string {
  return activeUserScope;
}

function indexKey(): string {
  return scopedKey(INDEX_SUFFIX);
}

function threadKey(id: string): string {
  return scopedKey(`${THREAD_PREFIX}${id}`);
}

function threadCacheMetaKey(id: string): string {
  return scopedKey(`${THREAD_CACHE_META_PREFIX}${id}`);
}

export function listThreads(): ThreadMeta[] {
  const items = readJSON<ThreadMeta[]>(indexKey(), []);
  return [...items].sort((a, b) => b.updatedAt - a.updatedAt);
}

export function getThread(id: string): ThreadMeta | null {
  const all = readJSON<ThreadMeta[]>(indexKey(), []);
  return all.find((t) => t.id === id) ?? null;
}

export function createThread(
  id: string,
  title?: string,
  options?: Partial<
    Pick<ThreadMeta, "createdAt" | "updatedAt" | "isPinned" | "pinnedAt">
  >,
): ThreadMeta {
  const now = Date.now();
  const meta: ThreadMeta = {
    id,
    title: title?.trim() || "New chat",
    createdAt: options?.createdAt ?? now,
    updatedAt: options?.updatedAt ?? now,
    isPinned: options?.isPinned,
    pinnedAt: options?.pinnedAt,
  };
  const all = readJSON<ThreadMeta[]>(indexKey(), []);
  const filtered = all.filter((t) => t.id !== id);
  writeJSON(indexKey(), [meta, ...filtered]);
  return meta;
}

export function renameThread(id: string, title: string): void {
  const trimmed = title.trim();
  if (!trimmed) return;
  const all = readJSON<ThreadMeta[]>(indexKey(), []);
  const next = all.map((t) =>
    t.id === id
      ? { ...t, title: trimmed.slice(0, MAX_TITLE_LEN), updatedAt: Date.now() }
      : t,
  );
  writeJSON(indexKey(), next);
}

export function deleteThread(id: string): void {
  const all = readJSON<ThreadMeta[]>(indexKey(), []);
  writeJSON(
    indexKey(),
    all.filter((t) => t.id !== id),
  );
  if (isBrowser()) {
    try {
      window.localStorage.removeItem(threadKey(id));
      window.localStorage.removeItem(threadCacheMetaKey(id));
    } catch {
      // ignore
    }
  }
}

export function pinThread(id: string): void {
  const all = readJSON<ThreadMeta[]>(indexKey(), []);
  const now = Date.now();
  const next = all.map((t) =>
    t.id === id ? { ...t, isPinned: true, pinnedAt: now } : t,
  );
  writeJSON(indexKey(), next);
}

export function unpinThread(id: string): void {
  const all = readJSON<ThreadMeta[]>(indexKey(), []);
  const next = all.map((t) =>
    t.id === id ? { ...t, isPinned: false, pinnedAt: undefined } : t,
  );
  writeJSON(indexKey(), next);
}

/**
 * Update thread timestamps (and optionally title if still the default).
 * Creates the thread if it doesn't exist.
 */
export function touchThread(id: string, suggestedTitle?: string): void {
  const all = readJSON<ThreadMeta[]>(indexKey(), []);
  const existing = all.find((t) => t.id === id);
  const now = Date.now();
  const cleanSuggested = suggestedTitle?.trim().slice(0, MAX_TITLE_LEN);

  if (!existing) {
    const meta: ThreadMeta = {
      id,
      title: cleanSuggested || "New chat",
      createdAt: now,
      updatedAt: now,
    };
    writeJSON(indexKey(), [meta, ...all]);
    return;
  }

  const next = all.map((t) => {
    if (t.id !== id) return t;
    const shouldUpdateTitle =
      cleanSuggested && (t.title === "New chat" || !t.title);
    return {
      ...t,
      title: shouldUpdateTitle ? cleanSuggested : t.title,
      updatedAt: now,
    };
  });
  writeJSON(indexKey(), next);
}

export function loadMessages(id: string): ExportedMessageRepository {
  return sanitizeMessageRepository(
    readJSON<ExportedMessageRepository>(threadKey(id), { messages: [] }),
  );
}

export function saveMessages(
  id: string,
  repo: ExportedMessageRepository,
): void {
  writeJSON(threadKey(id), sanitizeMessageRepository(repo));
  writeJSON(threadCacheMetaKey(id), { cachedAt: Date.now() });
}

export function getMessagesCachedAt(id: string): number | null {
  const meta = readJSON<{ cachedAt?: unknown } | null>(
    threadCacheMetaKey(id),
    null,
  );
  return typeof meta?.cachedAt === "number" ? meta.cachedAt : null;
}

export function appendMessage(
  id: string,
  item: ExportedMessageRepositoryItem,
): void {
  const repo = loadMessages(id);
  const cleanItem = sanitizeMessageItem(item);
  const messageId = cleanItem.message.id;
  const existingIndex = repo.messages.findIndex(
    (m) => m.message.id === messageId,
  );
  const nextMessages =
    existingIndex >= 0
      ? repo.messages.map((m, i) => (i === existingIndex ? cleanItem : m))
      : [...repo.messages, cleanItem];

  saveMessages(id, {
    headId: messageId,
    messages: nextMessages,
  });
}

/**
 * Extract a short title from a thread's first user message.
 * Returns null if no suitable text content is found.
 */
export function deriveTitleFromRepo(
  repo: ExportedMessageRepository,
): string | null {
  for (const item of repo.messages) {
    const msg = item.message;
    if (msg.role !== "user") continue;
    const parts = msg.content as ReadonlyArray<{ type: string; text?: string }>;
    if (!Array.isArray(parts)) continue;
    for (const part of parts) {
      if (part.type === "text" && typeof part.text === "string") {
        const trimmed = part.text.trim().replace(/\s+/g, " ");
        if (trimmed) return trimmed.slice(0, MAX_TITLE_LEN);
      }
    }
  }
  return null;
}
