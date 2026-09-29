"use client";

import {
  type FormEvent,
  memo,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import {
  MessagesSquare,
  MoreHorizontal,
  PanelLeftClose,
  PanelRightClose,
  PencilIcon,
  Pin,
  PinOff,
  SearchIcon,
  SquarePen,
  Trash2,
  X,
} from "lucide-react";

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { SearchInput } from "@/components/ui/search-input";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { useChatThreads } from "@/lib/chat/chat-threads-context";
import type { ThreadMeta } from "@/lib/chat/thread-store";
import { cn } from "@/lib/utils";

export type ThreadsSidebarProps = {
  collapsed: boolean;
  onToggleCollapse: () => void;
  isMobile?: boolean;
  onClose?: () => void;
};

// Above this many visible threads the grouped layout is replaced by a single
// windowed (virtualized) flat list so the DOM node count stays bounded.
const VIRTUALIZE_THRESHOLD = 50;
const ROW_HEIGHT = 50;
const ROW_OVERSCAN = 8;
const TIMESTAMP_REFRESH_MS = 60_000;
const SEARCH_DEBOUNCE_MS = 250;

function formatRelative(ts: number, now: number): string {
  const diff = now - ts;
  const min = 60_000;
  const hr = 60 * min;
  const day = 24 * hr;
  if (diff < min) return "just now";
  if (diff < hr) return `${Math.floor(diff / min)}m ago`;
  if (diff < day) return `${Math.floor(diff / hr)}h ago`;
  if (diff < 7 * day) return `${Math.floor(diff / day)}d ago`;
  return new Date(ts).toLocaleDateString();
}

/** Ticks once a minute so relative timestamps stay current without per-row timers. */
function useNow(intervalMs: number): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), intervalMs);
    return () => clearInterval(id);
  }, [intervalMs]);
  return now;
}

/** Debounce a fast-changing value (e.g. the search query). */
function useDebounced<T>(value: T, delayMs: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setDebounced(value), delayMs);
    return () => clearTimeout(id);
  }, [value, delayMs]);
  return debounced;
}

function pinnedRank(t: ThreadMeta): number {
  return t.pinnedAt ?? t.updatedAt;
}

function groupThreads(threads: ThreadMeta[]) {
  const now = Date.now();
  const day = 24 * 60 * 60 * 1000;
  const groups = {
    pinned: [] as ThreadMeta[],
    today: [] as ThreadMeta[],
    yesterday: [] as ThreadMeta[],
    week: [] as ThreadMeta[],
    older: [] as ThreadMeta[],
  };
  for (const t of threads) {
    if (t.isPinned) {
      groups.pinned.push(t);
      continue;
    }
    const diff = now - t.updatedAt;
    if (diff < day) groups.today.push(t);
    else if (diff < 2 * day) groups.yesterday.push(t);
    else if (diff < 7 * day) groups.week.push(t);
    else groups.older.push(t);
  }
  groups.pinned.sort((a, b) => pinnedRank(b) - pinnedRank(a));
  return groups;
}

/** Flat, pinned-first ordering used by the virtualized list. */
function flattenThreads(threads: ThreadMeta[]): ThreadMeta[] {
  const pinned = threads
    .filter((t) => t.isPinned)
    .sort((a, b) => pinnedRank(b) - pinnedRank(a));
  const rest = threads
    .filter((t) => !t.isPinned)
    .sort((a, b) => b.updatedAt - a.updatedAt);
  return [...pinned, ...rest];
}

export function ThreadsSidebar({
  collapsed,
  onToggleCollapse,
  isMobile = false,
  onClose,
}: ThreadsSidebarProps) {
  const {
    threads,
    activeThreadId,
    isDraftThread,
    selectThread,
    newThread,
    deleteThread,
    renameThread,
    pinThread,
    unpinThread,
  } = useChatThreads();

  const [query, setQuery] = useState("");
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameValue, setRenameValue] = useState("");
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const renameInputRef = useRef<HTMLInputElement>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);

  const now = useNow(TIMESTAMP_REFRESH_MS);
  const debouncedQuery = useDebounced(query, SEARCH_DEBOUNCE_MS);
  const railCollapsed = isMobile ? false : collapsed;
  // A draft thread is not yet committed, so no list item should look active.
  const selectedId = isDraftThread ? "" : activeThreadId;

  const filtered = useMemo(() => {
    const q = debouncedQuery.trim().toLowerCase();
    if (!q) return threads;
    return threads.filter((t) => t.title.toLowerCase().includes(q));
  }, [threads, debouncedQuery]);

  const grouped = useMemo(() => groupThreads(filtered), [filtered]);
  const useVirtualList = filtered.length > VIRTUALIZE_THRESHOLD;
  const flatThreads = useMemo(
    () => (useVirtualList ? flattenThreads(filtered) : []),
    [filtered, useVirtualList],
  );

  useEffect(() => {
    if (renamingId && renameInputRef.current) {
      renameInputRef.current.focus();
      renameInputRef.current.select();
    }
  }, [renamingId]);

  const startRename = useCallback((thread: ThreadMeta) => {
    setRenamingId(thread.id);
    setRenameValue(thread.title);
  }, []);

  const submitRename = useCallback(
    (e: FormEvent) => {
      e.preventDefault();
      setRenamingId((current) => {
        if (current && renameValue.trim()) renameThread(current, renameValue);
        return null;
      });
      setRenameValue("");
    },
    [renameValue, renameThread],
  );

  const cancelRename = useCallback(() => setRenamingId(null), []);

  const handleSelect = useCallback(
    (id: string) => {
      selectThread(id);
      if (isMobile) onClose?.();
    },
    [selectThread, isMobile, onClose],
  );

  const handleNew = useCallback(() => {
    newThread();
    if (isMobile) onClose?.();
  }, [newThread, isMobile, onClose]);

  // Keyboard shortcuts: "/" focuses search (outside text fields; Cmd/Ctrl+K is
  // owned by the global command palette), Cmd/Ctrl+Shift+O starts a new chat.
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (isMobile) return;
      const key = e.key.toLowerCase();
      if (key === "/" && !e.metaKey && !e.ctrlKey && !e.altKey) {
        const target = e.target as HTMLElement | null;
        const tag = target?.tagName;
        if (
          target?.isContentEditable ||
          tag === "INPUT" ||
          tag === "TEXTAREA" ||
          tag === "SELECT"
        )
          return;
        e.preventDefault();
        if (collapsed) onToggleCollapse();
        requestAnimationFrame(() => searchInputRef.current?.focus());
        return;
      }
      if ((e.metaKey || e.ctrlKey) && e.shiftKey && key === "o") {
        e.preventDefault();
        handleNew();
      }
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [collapsed, isMobile, onToggleCollapse, handleNew]);

  const deletingThread = useMemo(
    () =>
      deletingId ? (threads.find((t) => t.id === deletingId) ?? null) : null,
    [deletingId, threads],
  );

  const rowProps = {
    selectedId,
    renamingId,
    renameValue,
    renameInputRef,
    now,
    onSelect: handleSelect,
    onRenameStart: startRename,
    onRenameChange: setRenameValue,
    onRenameSubmit: submitRename,
    onRenameCancel: cancelRename,
    onRequestDelete: setDeletingId,
    onPin: pinThread,
    onUnpin: unpinThread,
  };

  const totalCount = threads.length;

  return (
    <TooltipProvider delayDuration={0}>
      <div
        className={cn(
          "flex h-full min-h-0 flex-col text-foreground transition-[width] duration-200 ease-fluent motion-reduce:transition-none",
          isMobile ? "w-full" : railCollapsed ? "w-12" : "w-72",
        )}
      >
        {/* Header */}
        <div
          className={cn(
            "flex h-12 shrink-0 items-center gap-2 border-b border-neutral-stroke2 px-3",
            railCollapsed && "justify-center px-1",
          )}
        >
          {!railCollapsed ? (
            <>
              <div className="flex min-w-0 flex-1 items-center gap-2">
                <h2 className="text-subtitle text-foreground">Chats</h2>
                {totalCount > 0 ? (
                  <span className="metric text-caption text-muted-foreground">
                    {totalCount}
                  </span>
                ) : null}
              </div>
              {isMobile ? (
                <Button
                  variant="subtle"
                  size="icon"
                  onClick={onClose}
                  aria-label="Close chats panel"
                >
                  <X className="size-4" strokeWidth={1.5} />
                </Button>
              ) : (
                <Tooltip>
                  <TooltipTrigger asChild>
                    <Button
                      variant="subtle"
                      size="icon"
                      onClick={onToggleCollapse}
                      aria-label="Collapse chats panel"
                    >
                      <PanelLeftClose className="size-4" strokeWidth={1.5} />
                    </Button>
                  </TooltipTrigger>
                  <TooltipContent side="right">Collapse</TooltipContent>
                </Tooltip>
              )}
            </>
          ) : (
            <Tooltip>
              <TooltipTrigger asChild>
                <Button
                  variant="subtle"
                  size="icon"
                  onClick={onToggleCollapse}
                  aria-label="Expand chats panel"
                >
                  <PanelRightClose className="size-4" strokeWidth={1.5} />
                </Button>
              </TooltipTrigger>
              <TooltipContent side="right">Expand chats</TooltipContent>
            </Tooltip>
          )}
        </div>

        {/* New chat */}
        <div className={cn("px-3 pt-3", railCollapsed && "px-2")}>
          {railCollapsed ? (
            <Tooltip>
              <TooltipTrigger asChild>
                <Button size="icon" onClick={handleNew} aria-label="New chat">
                  <SquarePen className="size-4" strokeWidth={1.5} />
                </Button>
              </TooltipTrigger>
              <TooltipContent side="right">New chat</TooltipContent>
            </Tooltip>
          ) : (
            <Button onClick={handleNew} className="w-full justify-start gap-2">
              <SquarePen className="size-4" strokeWidth={1.5} />
              <span className="flex-1 text-left">New chat</span>
              {!isMobile ? (
                <kbd className="hidden font-sans text-caption text-primary-foreground/80 xl:inline">
                  ⇧⌘O
                </kbd>
              ) : null}
            </Button>
          )}
        </div>

        {/* Search */}
        {!railCollapsed ? (
          <div className="px-3 pt-2">
            <SearchInput
              ref={searchInputRef}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onClear={() => {
                setQuery("");
                searchInputRef.current?.focus();
              }}
              onKeyDown={(e) => {
                if (e.key === "Escape" && query) {
                  e.preventDefault();
                  setQuery("");
                }
              }}
              placeholder={isMobile ? "Search chats" : "Search chats ( / )"}
              aria-label="Search chats"
            />
          </div>
        ) : null}

        {/* Threads list */}
        <div className="mt-2 min-h-0 flex-1 scrollbar-thin overflow-y-auto px-2 pb-3">
          {filtered.length === 0 ? (
            !railCollapsed ? (
              <div role="status" className="mx-1 mt-4 animate-fade-in">
                <EmptyState
                  size="sm"
                  icon={debouncedQuery ? SearchIcon : MessagesSquare}
                  title={debouncedQuery ? "No matches" : "No chats yet"}
                  description={
                    debouncedQuery
                      ? "Try a different search term."
                      : "Start a conversation and it will show up here."
                  }
                  className="rounded-lg border border-neutral-stroke2"
                />
              </div>
            ) : null
          ) : railCollapsed ? (
            <ul className="flex flex-col items-center gap-1">
              {filtered.slice(0, 12).map((t) => (
                <li key={t.id}>
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <button
                        type="button"
                        onClick={() => handleSelect(t.id)}
                        aria-current={t.id === selectedId ? "page" : undefined}
                        className={cn(
                          "relative flex size-8 items-center justify-center rounded-md text-caption font-semibold focus-ring transition-colors duration-100",
                          t.id === selectedId
                            ? "bg-subtle-selected text-brand-foreground before:absolute before:top-1/2 before:-left-1 before:h-4 before:w-1 before:-translate-y-1/2 before:rounded-full before:bg-primary"
                            : "text-muted-foreground hover:bg-subtle-hover hover:text-foreground",
                        )}
                        aria-label={t.title}
                      >
                        {t.title.slice(0, 1).toUpperCase() || "C"}
                      </button>
                    </TooltipTrigger>
                    <TooltipContent side="right" className="max-w-[240px]">
                      <p className="truncate">{t.title}</p>
                    </TooltipContent>
                  </Tooltip>
                </li>
              ))}
            </ul>
          ) : useVirtualList ? (
            <VirtualThreadList threads={flatThreads} {...rowProps} />
          ) : (
            <div className="flex flex-col gap-3">
              <ThreadGroup
                label="Pinned"
                threads={grouped.pinned}
                isPinnedGroup
                {...rowProps}
              />
              <ThreadGroup
                label="Today"
                threads={grouped.today}
                {...rowProps}
              />
              <ThreadGroup
                label="Yesterday"
                threads={grouped.yesterday}
                {...rowProps}
              />
              <ThreadGroup
                label="Previous 7 days"
                threads={grouped.week}
                {...rowProps}
              />
              <ThreadGroup
                label="Older"
                threads={grouped.older}
                {...rowProps}
              />
            </div>
          )}
        </div>
      </div>

      {/* Delete confirmation */}
      <AlertDialog
        open={deletingId !== null}
        onOpenChange={(open) => !open && setDeletingId(null)}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete chat?</AlertDialogTitle>
            <AlertDialogDescription>
              {deletingThread
                ? `"${deletingThread.title}" and its messages will be permanently removed. This cannot be undone.`
                : "This chat and its messages will be permanently removed. This cannot be undone."}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Cancel</AlertDialogCancel>
            <AlertDialogAction
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90 active:bg-destructive/80"
              onClick={() => {
                if (deletingId) deleteThread(deletingId);
                setDeletingId(null);
              }}
            >
              Delete
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </TooltipProvider>
  );
}

// Shared row rendering

type ThreadRowCallbacks = {
  selectedId: string;
  renamingId: string | null;
  renameValue: string;
  renameInputRef: React.RefObject<HTMLInputElement | null>;
  now: number;
  onSelect: (id: string) => void;
  onRenameStart: (t: ThreadMeta) => void;
  onRenameChange: (value: string) => void;
  onRenameSubmit: (e: FormEvent) => void;
  onRenameCancel: () => void;
  onRequestDelete: (id: string) => void;
  onPin: (id: string) => void;
  onUnpin: (id: string) => void;
};

type ThreadRowProps = ThreadRowCallbacks & { thread: ThreadMeta };

const ThreadRow = memo(function ThreadRow({
  thread,
  selectedId,
  renamingId,
  renameValue,
  renameInputRef,
  now,
  onSelect,
  onRenameStart,
  onRenameChange,
  onRenameSubmit,
  onRenameCancel,
  onRequestDelete,
  onPin,
  onUnpin,
}: ThreadRowProps) {
  const active = thread.id === selectedId;
  const isRenaming = renamingId === thread.id;
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <div
      className={cn(
        "group relative flex h-12 items-center gap-1 rounded-md pr-1 pl-3 text-body transition-colors duration-100 ease-fluent",
        active
          ? "bg-subtle-selected text-foreground"
          : "text-foreground hover:bg-subtle-hover",
      )}
    >
      {active ? (
        <span
          aria-hidden
          className="absolute top-1/2 left-0 h-5 w-1 -translate-y-1/2 rounded-full bg-primary"
        />
      ) : null}
      {isRenaming ? (
        <form
          onSubmit={onRenameSubmit}
          className="flex w-full items-center gap-1"
        >
          <Input
            ref={renameInputRef}
            value={renameValue}
            onChange={(e) => onRenameChange(e.target.value)}
            onBlur={onRenameSubmit}
            onKeyDown={(e) => {
              if (e.key === "Escape") {
                e.preventDefault();
                onRenameCancel();
              }
            }}
            aria-label="Rename chat"
            className="h-8"
          />
        </form>
      ) : (
        <>
          <button
            type="button"
            onClick={() => onSelect(thread.id)}
            aria-current={active ? "page" : undefined}
            title={thread.title}
            className="min-w-0 flex-1 rounded-sm text-left focus-ring"
          >
            <p
              className={cn(
                "flex items-center gap-1.5 truncate text-body",
                active && "font-semibold",
              )}
            >
              {thread.isPinned && (
                <Pin
                  className="size-3 shrink-0 rotate-45 text-primary"
                  strokeWidth={1.5}
                />
              )}
              <span className="truncate">{thread.title}</span>
            </p>
            <p className="truncate metric text-caption text-muted-foreground">
              {formatRelative(thread.updatedAt, now)}
            </p>
          </button>
          <div
            className={cn(
              "flex shrink-0 items-center transition-opacity duration-100",
              active || menuOpen
                ? "opacity-100"
                : "opacity-0 group-hover:opacity-100 focus-within:opacity-100",
            )}
          >
            <Tooltip>
              <TooltipTrigger asChild>
                <Button
                  variant="subtle"
                  size="icon-sm"
                  className="hidden sm:inline-flex"
                  onClick={() =>
                    thread.isPinned ? onUnpin(thread.id) : onPin(thread.id)
                  }
                  aria-label={thread.isPinned ? "Unpin chat" : "Pin chat"}
                >
                  {thread.isPinned ? (
                    <PinOff className="size-4" strokeWidth={1.5} />
                  ) : (
                    <Pin className="size-4" strokeWidth={1.5} />
                  )}
                </Button>
              </TooltipTrigger>
              <TooltipContent side="top">
                {thread.isPinned ? "Unpin" : "Pin"}
              </TooltipContent>
            </Tooltip>
            <DropdownMenu open={menuOpen} onOpenChange={setMenuOpen}>
              <DropdownMenuTrigger asChild>
                <Button
                  variant="subtle"
                  size="icon-sm"
                  aria-label="Thread actions"
                >
                  <MoreHorizontal className="size-4" strokeWidth={1.5} />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-40">
                {thread.isPinned ? (
                  <DropdownMenuItem onClick={() => onUnpin(thread.id)}>
                    <PinOff className="mr-2 size-4" strokeWidth={1.5} />
                    Unpin
                  </DropdownMenuItem>
                ) : (
                  <DropdownMenuItem onClick={() => onPin(thread.id)}>
                    <Pin className="mr-2 size-4" strokeWidth={1.5} />
                    Pin
                  </DropdownMenuItem>
                )}
                <DropdownMenuItem onClick={() => onRenameStart(thread)}>
                  <PencilIcon className="mr-2 size-4" strokeWidth={1.5} />
                  Rename
                </DropdownMenuItem>
                <DropdownMenuSeparator />
                <DropdownMenuItem
                  onClick={() => onRequestDelete(thread.id)}
                  className="text-destructive focus:text-destructive"
                >
                  <Trash2 className="mr-2 size-4" strokeWidth={1.5} />
                  Delete
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </>
      )}
    </div>
  );
});

// Grouped (default) layout

type ThreadGroupProps = ThreadRowCallbacks & {
  label: string;
  threads: ThreadMeta[];
  isPinnedGroup?: boolean;
};

function ThreadGroup({
  label,
  threads,
  isPinnedGroup = false,
  ...rowProps
}: ThreadGroupProps) {
  if (threads.length === 0) return null;

  return (
    <section aria-label={label} className="animate-fade-in">
      <h3 className="mb-0.5 flex h-7 items-center gap-1.5 px-3 text-caption font-semibold text-muted-foreground">
        {isPinnedGroup && (
          <Pin className="size-3 rotate-45" strokeWidth={1.5} />
        )}
        {label}
      </h3>
      <ul className="flex flex-col gap-0.5">
        {threads.map((t) => (
          <li key={t.id}>
            <ThreadRow thread={t} {...rowProps} />
          </li>
        ))}
      </ul>
    </section>
  );
}

// Virtualized (large list) layout

type VirtualThreadListProps = ThreadRowCallbacks & { threads: ThreadMeta[] };

function VirtualThreadList({ threads, ...rowProps }: VirtualThreadListProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [scrollTop, setScrollTop] = useState(0);
  const [viewportHeight, setViewportHeight] = useState(0);

  useEffect(() => {
    // The scroll container is the ancestor `.overflow-y-auto` element.
    const el = containerRef.current?.closest<HTMLElement>(".overflow-y-auto");
    if (!el) return;
    const onScroll = () => setScrollTop(el.scrollTop);
    const measure = () => setViewportHeight(el.clientHeight);
    measure();
    el.addEventListener("scroll", onScroll, { passive: true });
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => {
      el.removeEventListener("scroll", onScroll);
      ro.disconnect();
    };
  }, []);

  const total = threads.length;
  const start = Math.max(0, Math.floor(scrollTop / ROW_HEIGHT) - ROW_OVERSCAN);
  const end = Math.min(
    total,
    Math.ceil((scrollTop + viewportHeight) / ROW_HEIGHT) + ROW_OVERSCAN,
  );
  const visible = threads.slice(start, end);

  return (
    <div
      ref={containerRef}
      style={{ height: total * ROW_HEIGHT }}
      className="relative"
    >
      <ul
        className="absolute inset-x-0 top-0 flex flex-col"
        style={{ transform: `translateY(${start * ROW_HEIGHT}px)` }}
      >
        {visible.map((t) => (
          <li key={t.id} style={{ height: ROW_HEIGHT }}>
            <ThreadRow thread={t} {...rowProps} />
          </li>
        ))}
      </ul>
    </div>
  );
}
