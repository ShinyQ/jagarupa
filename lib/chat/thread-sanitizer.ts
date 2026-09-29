"use client";

import type {
  ExportedMessageRepository,
  ExportedMessageRepositoryItem,
  ThreadMessage,
} from "@assistant-ui/react";

/**
 * Defensive serialization helpers for chat messages.
 *
 * assistant-ui messages can contain non-serializable values (functions, React
 * elements, circular references, non-finite numbers). Before anything is written
 * to localStorage or sent to the backend it must be reduced to plain JSON so the
 * round-trip is lossless and never throws.
 */

type JsonValue =
  string | number | boolean | null | JsonValue[] | { [key: string]: JsonValue };

function isPlainObject(value: object): boolean {
  const prototype = Object.getPrototypeOf(value);
  return prototype === Object.prototype || prototype === null;
}

function isReactElementLike(value: object): boolean {
  return typeof (value as { $$typeof?: unknown }).$$typeof === "symbol";
}

function createFallbackId(): string {
  return (
    globalThis.crypto?.randomUUID?.() ?? `msg-${Date.now()}-${Math.random()}`
  );
}

export function sanitizeJsonValue(
  value: unknown,
  seen = new WeakSet<object>(),
): JsonValue | undefined {
  if (value == null) return null;

  switch (typeof value) {
    case "string":
    case "boolean":
      return value;
    case "number":
      return Number.isFinite(value) ? value : null;
    case "bigint":
    case "function":
    case "symbol":
    case "undefined":
      return undefined;
    case "object":
      break;
  }

  if (value instanceof Date) {
    return Number.isNaN(value.getTime()) ? undefined : value.toISOString();
  }

  if (seen.has(value)) return undefined;
  seen.add(value);

  if (Array.isArray(value)) {
    return value.map((item) => sanitizeJsonValue(item, seen) ?? null);
  }

  if (!isPlainObject(value) || isReactElementLike(value)) {
    return undefined;
  }

  const clean: { [key: string]: JsonValue } = {};
  for (const [key, item] of Object.entries(value)) {
    const cleanItem = sanitizeJsonValue(item, seen);
    if (cleanItem !== undefined) clean[key] = cleanItem;
  }
  return clean;
}

function cleanString(value: unknown, fallback: string): string {
  return typeof value === "string" && value.trim() ? value : fallback;
}

function cleanNullableString(value: unknown): string | null {
  return typeof value === "string" ? value : null;
}

function cleanCreatedAt(value: unknown): Date {
  const date =
    value instanceof Date
      ? value
      : typeof value === "string" || typeof value === "number"
        ? new Date(value)
        : new Date();
  return Number.isNaN(date.getTime()) ? new Date() : date;
}

function defaultMetadata(
  role: ThreadMessage["role"],
): ThreadMessage["metadata"] {
  if (role === "assistant") {
    return {
      unstable_state: null,
      unstable_annotations: [],
      unstable_data: [],
      steps: [],
      custom: {},
    };
  }
  return { custom: {} };
}

function cleanMetadata(
  value: unknown,
  role: ThreadMessage["role"],
): ThreadMessage["metadata"] {
  const clean = sanitizeJsonValue(value);
  if (clean && !Array.isArray(clean) && typeof clean === "object") {
    return {
      ...defaultMetadata(role),
      ...clean,
    } as unknown as ThreadMessage["metadata"];
  }
  return defaultMetadata(role);
}

function cleanContent(value: unknown): ThreadMessage["content"] {
  const clean = sanitizeJsonValue(value);
  return (Array.isArray(clean)
    ? clean
    : []) as unknown as ThreadMessage["content"];
}

function cleanAttachments(value: unknown): ThreadMessage["attachments"] {
  const clean = sanitizeJsonValue(value);
  return (Array.isArray(clean)
    ? clean
    : []) as unknown as ThreadMessage["attachments"];
}

function cleanStatus(value: unknown): ThreadMessage["status"] {
  const clean = sanitizeJsonValue(value);
  if (clean && !Array.isArray(clean) && typeof clean === "object") {
    return clean as unknown as ThreadMessage["status"];
  }
  return { type: "complete", reason: "stop" } as ThreadMessage["status"];
}

export function sanitizeMessageItem(
  item: ExportedMessageRepositoryItem,
): ExportedMessageRepositoryItem {
  const rawItem = item as unknown as {
    parentId?: unknown;
    message?: {
      id?: unknown;
      role?: unknown;
      content?: unknown;
      createdAt?: unknown;
      metadata?: unknown;
      attachments?: unknown;
      status?: unknown;
    };
  };
  const rawMessage = rawItem.message ?? {};
  const role: ThreadMessage["role"] =
    rawMessage.role === "assistant" ? "assistant" : "user";

  const base = {
    id: cleanString(rawMessage.id, createFallbackId()),
    role,
    content: cleanContent(rawMessage.content),
    createdAt: cleanCreatedAt(rawMessage.createdAt),
    metadata: cleanMetadata(rawMessage.metadata, role),
  };

  const message =
    role === "assistant"
      ? ({
          ...base,
          status: cleanStatus(rawMessage.status),
        } as unknown)
      : ({
          ...base,
          attachments: cleanAttachments(rawMessage.attachments),
        } as unknown);

  return {
    parentId: cleanNullableString(rawItem.parentId),
    message,
  } as ExportedMessageRepositoryItem;
}

export function sanitizeMessageRepository(
  repo: ExportedMessageRepository | null | undefined,
): ExportedMessageRepository {
  if (!repo) return { headId: null, messages: [] };
  const rawRepo = repo as unknown as { headId?: unknown; messages?: unknown };
  const rawMessages = Array.isArray(rawRepo.messages) ? rawRepo.messages : [];
  const messages = rawMessages.map((item) =>
    sanitizeMessageItem(item as ExportedMessageRepositoryItem),
  );

  return {
    headId: cleanNullableString(rawRepo.headId),
    messages,
  };
}
