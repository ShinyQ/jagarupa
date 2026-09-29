"use client";

import {
  createContext,
  type ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

import { useDashboard } from "@/lib/dashboard-context";

import { sendOrQueue, startOutboxFlusher } from "./sync-outbox";
import {
  createThread,
  deleteThread as deleteThreadFromStore,
  getThread,
  getThreadStoreScope,
  listThreads,
  pinThread as pinThreadInStore,
  renameThread as renameThreadInStore,
  setThreadStoreScope,
  type ThreadMeta,
  unpinThread as unpinThreadInStore,
} from "./thread-store";

const ACTIVE_THREAD_KEY = "active-thread-id";

function activeThreadStorageKey(): string {
  return `chat:${getThreadStoreScope()}:${ACTIVE_THREAD_KEY}`;
}

function writeActiveThreadId(id: string): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(activeThreadStorageKey(), id);
  } catch {
    // ignore localStorage write errors
  }
}

// ── Server sync helpers (durable: queued + retried via the sync outbox) ──────

function syncThreadToServer(meta: ThreadMeta): void {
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

function deleteThreadFromServer(id: string): void {
  sendOrQueue({ kind: "delete", threadId: id });
}

async function hydrateFromServer(): Promise<void> {
  try {
    const res = await fetch("/api/v1/threads");
    if (!res.ok) return;
    const records = (await res.json()) as Array<{
      id: string;
      title: string;
      created_at: number;
      updated_at: number;
      is_pinned: boolean;
      pinned_at?: number | null;
    }>;
    for (const r of records) {
      // Preserve server timestamps / pin state so ordering survives hydration.
      createThread(r.id, r.title, {
        createdAt: r.created_at,
        updatedAt: r.updated_at,
        isPinned: r.is_pinned,
        pinnedAt: r.pinned_at ?? undefined,
      });
    }
  } catch {
    // Network unavailable — silently skip
  }
}

// ── Context ───────────────────────────────────────────────────────────────────

type ChatThreadsContextValue = {
  threads: ThreadMeta[];
  activeThreadId: string;
  isDraftThread: boolean;
  commitDraftThread: () => void;
  selectThread: (id: string) => void;
  newThread: () => void;
  deleteThread: (id: string) => void;
  renameThread: (id: string, title: string) => void;
  pinThread: (id: string) => void;
  unpinThread: (id: string) => void;
};

const ChatThreadsContext = createContext<ChatThreadsContextValue | null>(null);

function generateThreadId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `t_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
}

function threadIdFromPathname(pathname: string): string | null {
  const routeThreadId = pathname.match(/\/chat\/([^/]+)/)?.[1];
  return routeThreadId ? decodeURIComponent(routeThreadId) : null;
}

function threadPath(id: string): string {
  return `/chat/${encodeURIComponent(id)}`;
}

export function ChatThreadsProvider({ children }: { children: ReactNode }) {
  const { user } = useDashboard();
  const [threads, setThreads] = useState<ThreadMeta[]>([]);
  const [activeThreadId, setActiveThreadId] = useState<string>("");
  const [isDraftThread, setIsDraftThread] = useState(false);

  const refresh = useCallback(() => {
    setThreads(listThreads());
  }, []);

  const commitDraftThread = useCallback(() => {
    if (!activeThreadId || !isDraftThread) return;
    setIsDraftThread(false);
    writeActiveThreadId(activeThreadId);
    window.history.replaceState(null, "", threadPath(activeThreadId));
  }, [activeThreadId, isDraftThread]);

  // Scope the store to the signed-in user, then hydrate + wire cross-tab sync.
  useEffect(() => {
    setThreadStoreScope(user?.id);
    const existing = listThreads();
    setThreads(existing);
    hydrateFromServer().then(() => setThreads(listThreads()));

    // Replay any writes that failed while offline (on reconnect + interval).
    const stopFlusher = startOutboxFlusher();

    const onChange = () => refresh();
    window.addEventListener("chat:threads-changed", onChange);
    window.addEventListener("storage", onChange);
    return () => {
      stopFlusher();
      window.removeEventListener("chat:threads-changed", onChange);
      window.removeEventListener("storage", onChange);
    };
  }, [refresh, user?.id]);

  // Resolve the active thread from the URL (deep links + back/forward).
  useEffect(() => {
    function syncFromLocation() {
      const id = threadIdFromPathname(window.location.pathname);
      if (id) {
        setActiveThreadId(id);
        setIsDraftThread(false);
        writeActiveThreadId(id);
        return;
      }
      // No thread in the URL — start a fresh draft.
      setActiveThreadId(generateThreadId());
      setIsDraftThread(true);
    }

    syncFromLocation();
    window.addEventListener("popstate", syncFromLocation);
    return () => window.removeEventListener("popstate", syncFromLocation);
  }, []);

  const selectThread = useCallback((id: string) => {
    setActiveThreadId(id);
    setIsDraftThread(false);
    writeActiveThreadId(id);
    if (window.location.pathname !== threadPath(id)) {
      window.history.pushState(null, "", threadPath(id));
    }
  }, []);

  const newThread = useCallback(() => {
    const id = generateThreadId();
    setActiveThreadId(id);
    setIsDraftThread(true);
    if (window.location.pathname !== "/chat") {
      window.history.pushState(null, "", "/chat");
    }
  }, []);

  const deleteThread = useCallback(
    (id: string) => {
      deleteThreadFromStore(id);
      deleteThreadFromServer(id);
      const remaining = listThreads();
      setThreads(remaining);
      if (id === activeThreadId) {
        if (remaining.length > 0) {
          selectThread(remaining[0].id);
        } else {
          newThread();
        }
      }
    },
    [activeThreadId, newThread, selectThread],
  );

  const renameThread = useCallback((id: string, title: string) => {
    renameThreadInStore(id, title);
    setThreads(listThreads());
    const meta = getThread(id);
    if (meta) syncThreadToServer(meta);
  }, []);

  const pinThread = useCallback((id: string) => {
    pinThreadInStore(id);
    setThreads(listThreads());
    window.dispatchEvent(new Event("chat:threads-changed"));
    const meta = getThread(id);
    if (meta) syncThreadToServer(meta);
  }, []);

  const unpinThread = useCallback((id: string) => {
    unpinThreadInStore(id);
    setThreads(listThreads());
    window.dispatchEvent(new Event("chat:threads-changed"));
    const meta = getThread(id);
    if (meta) syncThreadToServer(meta);
  }, []);

  const value = useMemo<ChatThreadsContextValue>(
    () => ({
      threads,
      activeThreadId,
      isDraftThread,
      commitDraftThread,
      selectThread,
      newThread,
      deleteThread,
      renameThread,
      pinThread,
      unpinThread,
    }),
    [
      threads,
      activeThreadId,
      isDraftThread,
      commitDraftThread,
      selectThread,
      newThread,
      deleteThread,
      renameThread,
      pinThread,
      unpinThread,
    ],
  );

  return (
    <ChatThreadsContext.Provider value={value}>
      {children}
    </ChatThreadsContext.Provider>
  );
}

export function useChatThreads(): ChatThreadsContextValue {
  const ctx = useContext(ChatThreadsContext);
  if (!ctx) {
    throw new Error("useChatThreads must be used inside <ChatThreadsProvider>");
  }
  return ctx;
}
