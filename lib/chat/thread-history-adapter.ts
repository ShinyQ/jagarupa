"use client";

import type {
  ExportedMessageRepository,
  ExportedMessageRepositoryItem,
  ThreadHistoryAdapter,
  ThreadMessage,
} from "@assistant-ui/react";

import { sendOrQueue } from "./sync-outbox";
import {
  sanitizeJsonValue,
  sanitizeMessageItem,
  sanitizeMessageRepository,
} from "./thread-sanitizer";
import {
  appendMessage,
  deriveTitleFromRepo,
  getMessagesCachedAt,
  getThread,
  loadMessages,
  saveMessages,
  touchThread,
} from "./thread-store";

// ── Backend message shape from GET /api/v1/threads/{id} ──────────────────────

const MESSAGE_CACHE_TTL_MS = 5 * 60 * 1000;

type BackendChatMessage = {
  id: string;
  conversation_id: string;
  role: "user" | "assistant";
  message: string;
  timestamp: string;
  parent_id?: string | null;
  head_id?: string | null;
  content?: ThreadMessage["content"] | null;
  metadata?: ThreadMessage["metadata"] | null;
  status?: ThreadMessage["status"] | null;
  attachments?: ThreadMessage["attachments"] | null;
};

// ── Translate CosmosDB list → ExportedMessageRepository ──────────────────────

function isBranchAwareMessage(msg: BackendChatMessage): boolean {
  return msg.parent_id != null || msg.head_id != null || msg.content != null;
}

function textFromContent(content: ThreadMessage["content"]): string {
  return content
    .map((part) => {
      if (!part || typeof part !== "object") return "";
      return part.type === "text" ? part.text : "";
    })
    .join("\n")
    .trim();
}

function messageText(item: ExportedMessageRepositoryItem): string {
  return textFromContent(item.message.content);
}

function normalizeMetadata(msg: BackendChatMessage): ThreadMessage["metadata"] {
  const clean = sanitizeJsonValue(msg.metadata);
  if (clean && !Array.isArray(clean) && typeof clean === "object") {
    return clean as unknown as ThreadMessage["metadata"];
  }
  if (msg.role === "assistant") {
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

function backendMessagesToRepo(
  messages: BackendChatMessage[],
): ExportedMessageRepository {
  if (messages.length === 0) return { headId: null, messages: [] };

  const headId = [...messages].reverse().find((msg) => msg.head_id)?.head_id;

  const items = messages.map((msg, i): ExportedMessageRepositoryItem => {
    const parentId = isBranchAwareMessage(msg)
      ? msg.parent_id
      : i === 0
        ? null
        : messages[i - 1].id;
    const createdAt = new Date(msg.timestamp);
    const cleanContent = sanitizeJsonValue(msg.content);
    const cleanAttachments = sanitizeJsonValue(msg.attachments);
    const cleanStatus = sanitizeJsonValue(msg.status);
    const content = Array.isArray(cleanContent)
      ? (cleanContent as unknown as ThreadMessage["content"])
      : [{ type: "text" as const, text: msg.message }];
    const attachments = Array.isArray(cleanAttachments)
      ? (cleanAttachments as unknown as ThreadMessage["attachments"])
      : [];
    const status =
      cleanStatus &&
      !Array.isArray(cleanStatus) &&
      typeof cleanStatus === "object"
        ? (cleanStatus as unknown as ThreadMessage["status"])
        : ({
            type: "complete" as const,
            reason: "stop" as const,
          } as ThreadMessage["status"]);

    const base = {
      id: msg.id,
      content,
      createdAt,
      metadata: normalizeMetadata(msg),
    };

    const message =
      msg.role === "user"
        ? ({
            ...base,
            role: "user" as const,
            attachments,
          } as unknown)
        : ({
            ...base,
            role: "assistant" as const,
            status,
          } as unknown);

    return { parentId, message } as ExportedMessageRepositoryItem;
  });

  return sanitizeMessageRepository({
    headId: headId ?? messages[messages.length - 1].id,
    messages: items,
  });
}

function serializeMessage(
  item: ExportedMessageRepositoryItem,
  repo: ExportedMessageRepository,
) {
  const cleanItem = sanitizeMessageItem(item);
  const cleanRepo = sanitizeMessageRepository(repo);
  const { message } = cleanItem;
  return {
    id: message.id,
    role: message.role,
    message: messageText(cleanItem),
    timestamp: message.createdAt.toISOString(),
    parent_id: cleanItem.parentId,
    head_id: cleanRepo.headId ?? message.id,
    content: sanitizeJsonValue(message.content),
    metadata: sanitizeJsonValue(message.metadata),
    status: sanitizeJsonValue(message.status),
    attachments: sanitizeJsonValue(message.attachments),
  };
}

// ── Fetch from BFF (which proxies to CosmosDB) ────────────────────────────────

async function fetchMessagesFromServer(
  threadId: string,
): Promise<ExportedMessageRepository | null> {
  try {
    const res = await fetch(`/api/v1/threads/${encodeURIComponent(threadId)}`, {
      signal: AbortSignal.timeout(8_000),
    });
    if (!res.ok) return null;
    const data: unknown = await res.json();
    if (!Array.isArray(data) || data.length === 0) return null;
    return backendMessagesToRepo(data as BackendChatMessage[]);
  } catch {
    return null;
  }
}

function hasCachedMessages(repo: ExportedMessageRepository): boolean {
  return repo.messages.length > 0;
}

function isCacheFresh(threadId: string): boolean {
  const cachedAt = getMessagesCachedAt(threadId);
  return cachedAt !== null && Date.now() - cachedAt < MESSAGE_CACHE_TTL_MS;
}

function refreshMessagesInBackground(threadId: string): void {
  fetchMessagesFromServer(threadId)
    .then((serverRepo) => {
      if (serverRepo && serverRepo.messages.length > 0) {
        saveMessages(threadId, sanitizeMessageRepository(serverRepo));
      }
    })
    .catch(() => {
      // The current view already has local cache; background refresh is best-effort.
    });
}

export async function prefetchThreadMessages(threadId: string): Promise<void> {
  const serverRepo = await fetchMessagesFromServer(threadId);
  if (serverRepo && serverRepo.messages.length > 0) {
    saveMessages(threadId, sanitizeMessageRepository(serverRepo));
  }
}

// ── Adapter ───────────────────────────────────────────────────────────────────

/**
 * Creates an assistant-ui history adapter that loads from CosmosDB first
 * (via the BFF proxy) and falls back to localStorage for offline or new threads.
 *
 * Message content and assistant-ui branch metadata are persisted to CosmosDB
 * through the BFF, so regenerated answers and tool output survive page refreshes.
 *
 * Emits a `chat:threads-changed` window event on every append so sidebar UI can
 * refresh its listing without prop drilling.
 */
export function createLocalThreadHistoryAdapter(
  threadId: string,
  options?: {
    isDraft?: boolean;
    onFirstAppend?: () => void;
    onLoadComplete?: () => void;
  },
): ThreadHistoryAdapter {
  let hasCommittedFirstAppend = false;

  function completeLoad(
    repo: ExportedMessageRepository,
  ): ExportedMessageRepository {
    options?.onLoadComplete?.();
    return repo;
  }

  return {
    async load(): Promise<ExportedMessageRepository> {
      let cachedRepo: ExportedMessageRepository | null = null;
      try {
        cachedRepo = loadMessages(threadId);
        if (hasCachedMessages(cachedRepo)) {
          if (!options?.isDraft && !isCacheFresh(threadId)) {
            refreshMessagesInBackground(threadId);
          }
          return completeLoad(cachedRepo);
        }
      } catch {
        cachedRepo = null;
      }

      try {
        if (!options?.isDraft) {
          // Prefer CosmosDB for cross-device persistence.
          const serverRepo = await fetchMessagesFromServer(threadId);
          if (serverRepo && serverRepo.messages.length > 0) {
            // Write back to localStorage as an offline cache.
            const cleanRepo = sanitizeMessageRepository(serverRepo);
            saveMessages(threadId, cleanRepo);
            return completeLoad(cleanRepo);
          }
        }
      } catch {
        // Never let a failed backend load crash the runtime.
      }
      // Fall back to localStorage (offline / new thread / DB disabled).
      try {
        return completeLoad(cachedRepo ?? loadMessages(threadId));
      } catch {
        return completeLoad({ headId: null, messages: [] });
      }
    },

    async append(item: ExportedMessageRepositoryItem): Promise<void> {
      const cleanItem = sanitizeMessageItem(item);
      appendMessage(threadId, cleanItem);
      if (!hasCommittedFirstAppend) {
        hasCommittedFirstAppend = true;
        options?.onFirstAppend?.();
      }
      const repo = loadMessages(threadId);
      const suggested = deriveTitleFromRepo(repo) ?? undefined;
      touchThread(threadId, suggested);
      if (typeof window !== "undefined") {
        window.dispatchEvent(new CustomEvent("chat:threads-changed"));
      }
      // Persist the message — retried via the durable outbox on failure.
      sendOrQueue({
        kind: "message",
        threadId,
        messageId: cleanItem.message.id,
        body: serializeMessage(cleanItem, repo),
      });

      // Sync thread metadata (title, timestamps).
      const meta = getThread(threadId);
      if (meta) {
        sendOrQueue({
          kind: "thread",
          threadId: meta.id,
          body: {
            id: meta.id,
            title: meta.title,
            created_at: meta.createdAt,
            updated_at: meta.updatedAt,
            is_pinned: meta.isPinned ?? false,
            pinned_at: meta.pinnedAt ?? null,
          },
        });
      }
    },
  };
}
