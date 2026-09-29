"use client";

import * as React from "react";

import { useRouter } from "next/navigation";

import * as DialogPrimitive from "@radix-ui/react-dialog";
import { clsx } from "clsx";
import {
  ArrowDown,
  ArrowUp,
  Bot,
  CornerDownLeft,
  History,
  LogOut,
  type LucideIcon,
  MessageSquare,
  MessageSquarePlus,
  Moon,
  PanelLeft,
  Plus,
  ScrollText,
  Search,
  Sun,
} from "lucide-react";

import { persistTheme } from "@/components/layout/theme-toggle";
import type { AgentSummary } from "@/lib/chat/agents";
import { listThreads, setThreadStoreScope } from "@/lib/chat/thread-store";
import {
  sectionOf,
  SHELL_SECTION_LABELS,
  SHELL_SECTION_ORDER,
} from "@/lib/nav/sections";
import {
  type ModifierKey,
  PALETTE_RECENT_STORAGE_KEY,
} from "@/lib/nav/shell-meta";
import type { NavItem } from "@/lib/types/nav";
import { cn } from "@/lib/utils";

export type CommandPaletteProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** Already RBAC-filtered navigation items. */
  items: NavItem[];
  /** Active user id; scopes the "Recent conversations" thread lookup. */
  userId?: string;
  /** Sign the current user out (wired from the app shell). */
  onSignOut?: () => void;
  /** Collapse/expand the sidebar (desktop) or open the drawer (mobile). */
  onToggleSidebar?: () => void;
  /** Platform modifier label used in shortcut hints. */
  modKey?: ModifierKey;
};

type CommandEntry = {
  id: string;
  label: string;
  description?: string;
  /** Display group heading. */
  group: string;
  /** Sort key derived from GROUP_ORDER. */
  groupOrder: number;
  icon: LucideIcon;
  /** Extra searchable text (keywords/aliases), not shown. */
  keywords?: string;
  /** Keyboard shortcut hint shown on the right. */
  shortcut?: string;
  onSelect: () => void;
};

// Group render order: recently visited pages and quick actions first, then the
// nav sections (Workspace, Build, Insights, Admin), then agents and threads.
const RECENT_PAGES = "Recent";
const QUICK_ACTIONS = "Quick actions";
const AGENTS_GROUP = "Agents";
const RECENT_GROUP = "Recent conversations";
const GROUP_ORDER = [
  RECENT_PAGES,
  QUICK_ACTIONS,
  ...SHELL_SECTION_ORDER.map((s) => SHELL_SECTION_LABELS[s]),
  AGENTS_GROUP,
  RECENT_GROUP,
];
const MAX_RECENT_PAGES = 4;

function readRecentPages(): string[] {
  try {
    const raw = localStorage.getItem(PALETTE_RECENT_STORAGE_KEY);
    const parsed: unknown = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed)
      ? parsed.filter((v): v is string => typeof v === "string")
      : [];
  } catch {
    return [];
  }
}

function rememberRecentPage(id: string) {
  try {
    const next = [id, ...readRecentPages().filter((v) => v !== id)].slice(
      0,
      MAX_RECENT_PAGES,
    );
    localStorage.setItem(PALETTE_RECENT_STORAGE_KEY, JSON.stringify(next));
  } catch {
    /* storage unavailable */
  }
}
const groupRank = (group: string) => {
  const i = GROUP_ORDER.indexOf(group);
  return i === -1 ? GROUP_ORDER.length : i;
};

function relativeTime(ms: number) {
  const diff = Math.max(0, Date.now() - ms);
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}

function Kbd({ children }: { children: React.ReactNode }) {
  return (
    <kbd className="inline-flex h-5 min-w-5 items-center justify-center gap-0.5 rounded-sm border border-hairline bg-card px-1 font-sans text-caption text-neutral-fg3">
      {children}
    </kbd>
  );
}

/**
 * Command palette (Cmd/Ctrl+K). Built on Radix Dialog rather than a new `cmdk`
 * dependency. It searches recently visited pages, quick actions, navigation
 * pages grouped by section (RBAC-filtered, with descriptions/keywords), your
 * AI agents, and recent conversations.
 */
export function CommandPalette({
  open,
  onOpenChange,
  items,
  userId,
  onSignOut,
  onToggleSidebar,
  modKey = "⌘",
}: CommandPaletteProps) {
  const router = useRouter();
  const [query, setQuery] = React.useState("");
  const [activeIndex, setActiveIndex] = React.useState(0);
  const [agents, setAgents] = React.useState<AgentSummary[]>([]);
  const [threads, setThreads] = React.useState<
    { id: string; title: string; updatedAt: number }[]
  >([]);
  const [recentPages, setRecentPages] = React.useState<string[]>([]);
  const listRef = React.useRef<HTMLUListElement>(null);
  const listId = React.useId();

  const go = React.useCallback(
    (href: string) => {
      onOpenChange(false);
      router.push(href);
    },
    [onOpenChange, router],
  );

  // Load agents + recent threads lazily each time the palette opens.
  React.useEffect(() => {
    if (!open) return;
    let cancelled = false;

    fetch("/api/v1/agents", { cache: "no-store" })
      .then((r) => (r.ok ? (r.json() as Promise<AgentSummary[]>) : []))
      .then((data) => {
        if (!cancelled) setAgents(Array.isArray(data) ? data : []);
      })
      .catch(() => {
        /* registry unavailable: just omit the group */
      });

    setRecentPages(readRecentPages());

    try {
      setThreadStoreScope(userId);
      setThreads(
        listThreads()
          .slice(0, 6)
          .map((t) => ({ id: t.id, title: t.title, updatedAt: t.updatedAt })),
      );
    } catch {
      /* no localStorage / SSR: omit the group */
    }

    return () => {
      cancelled = true;
    };
  }, [open, userId]);

  const hasNav = React.useCallback(
    (id: string) => items.some((i) => i.id === id && i.enabled !== false),
    [items],
  );

  const entries = React.useMemo<CommandEntry[]>(() => {
    const out: CommandEntry[] = [];

    // 0) Recently visited pages (only shown while the query is empty).
    for (const id of recentPages) {
      const item = items.find((i) => i.id === id && i.enabled !== false);
      if (!item) continue;
      out.push({
        id: `recent-${item.id}`,
        label: item.label,
        description: SHELL_SECTION_LABELS[sectionOf(item)],
        group: RECENT_PAGES,
        groupOrder: groupRank(RECENT_PAGES),
        icon: History,
        onSelect: () => {
          rememberRecentPage(item.id);
          go(item.href);
        },
      });
    }

    // 1) Quick actions, gated by the nav the user can actually reach.
    if (hasNav("chat")) {
      out.push({
        id: "action-new-chat",
        label: "New chat",
        description: "Start a fresh conversation",
        group: QUICK_ACTIONS,
        groupOrder: groupRank(QUICK_ACTIONS),
        icon: MessageSquarePlus,
        keywords: "new chat conversation start",
        onSelect: () => go("/chat"),
      });
    }
    if (hasNav("agents")) {
      out.push({
        id: "action-new-agent",
        label: "New agent",
        description: "Create an AI agent",
        group: QUICK_ACTIONS,
        groupOrder: groupRank(QUICK_ACTIONS),
        icon: Plus,
        keywords: "new agent create",
        onSelect: () => go("/agents/new"),
      });
    }
    if (hasNav("logs")) {
      out.push({
        id: "action-view-logs",
        label: "View logs",
        description: "Recent conversation telemetry",
        group: QUICK_ACTIONS,
        groupOrder: groupRank(QUICK_ACTIONS),
        icon: ScrollText,
        keywords: "logs audit telemetry",
        onSelect: () => go("/logs"),
      });
    }
    out.push({
      id: "action-toggle-theme",
      label: "Toggle theme",
      description: "Switch between light and dark",
      group: QUICK_ACTIONS,
      groupOrder: groupRank(QUICK_ACTIONS),
      icon:
        typeof document !== "undefined" &&
        document.documentElement.classList.contains("dark")
          ? Sun
          : Moon,
      keywords: "theme dark light appearance mode",
      onSelect: () => {
        const next = !document.documentElement.classList.contains("dark");
        document.documentElement.classList.toggle("dark", next);
        persistTheme(next ? "dark" : "light");
        onOpenChange(false);
      },
    });
    if (onToggleSidebar) {
      out.push({
        id: "action-toggle-sidebar",
        label: "Toggle sidebar",
        description: "Collapse or expand the navigation",
        group: QUICK_ACTIONS,
        groupOrder: groupRank(QUICK_ACTIONS),
        icon: PanelLeft,
        keywords: "sidebar navigation collapse expand rail menu",
        shortcut: modKey === "Ctrl" ? "Ctrl+B" : "⌘B",
        onSelect: () => {
          onOpenChange(false);
          onToggleSidebar();
        },
      });
    }
    if (onSignOut) {
      out.push({
        id: "action-sign-out",
        label: "Sign out",
        description: "End your session",
        group: QUICK_ACTIONS,
        groupOrder: groupRank(QUICK_ACTIONS),
        icon: LogOut,
        keywords: "sign out logout leave",
        onSelect: () => {
          onOpenChange(false);
          onSignOut();
        },
      });
    }

    // 2) Navigation pages (RBAC-filtered upstream), grouped by nav section.
    for (const item of items) {
      if (item.enabled === false) continue;
      const group = SHELL_SECTION_LABELS[sectionOf(item)];
      out.push({
        id: `nav-${item.id}`,
        label: item.label,
        description: item.description,
        group,
        groupOrder: groupRank(group),
        icon: item.icon,
        keywords: item.keywords?.join(" "),
        onSelect: () => {
          rememberRecentPage(item.id);
          go(item.href);
        },
      });
    }

    // 3) Agents: jump straight into a chat with a specific agent.
    for (const agent of agents) {
      out.push({
        id: `agent-${agent.name}`,
        label: agent.displayName || agent.name,
        description: agent.description || "Start a chat with this agent",
        group: AGENTS_GROUP,
        groupOrder: groupRank(AGENTS_GROUP),
        icon: Bot,
        keywords: `agent ${agent.name} ${agent.displayName ?? ""}`,
        onSelect: () => go(`/chat?agent=${encodeURIComponent(agent.name)}`),
      });
    }

    // 4) Recent conversations: resume a thread by title.
    for (const thread of threads) {
      out.push({
        id: `thread-${thread.id}`,
        label: thread.title || "Untitled conversation",
        description: `Last active ${relativeTime(thread.updatedAt)}`,
        group: RECENT_GROUP,
        groupOrder: groupRank(RECENT_GROUP),
        icon: MessageSquare,
        keywords: `conversation thread ${thread.title}`,
        onSelect: () => go(`/chat/${thread.id}`),
      });
    }

    return out;
  }, [
    items,
    agents,
    threads,
    recentPages,
    hasNav,
    go,
    onOpenChange,
    onSignOut,
    onToggleSidebar,
    modKey,
  ]);

  const filtered = React.useMemo(() => {
    const q = query.trim().toLowerCase();
    const matched = !q
      ? entries
      : entries
          .filter((e) => e.group !== RECENT_PAGES)
          .filter((e) =>
            `${e.label} ${e.description ?? ""} ${e.group} ${e.keywords ?? ""}`
              .toLowerCase()
              .includes(q),
          );
    // Stable sort into group order (entries are already in per-group order).
    return matched
      .map((e, i) => ({ e, i }))
      .sort((a, b) => a.e.groupOrder - b.e.groupOrder || a.i - b.i)
      .map(({ e }) => e);
  }, [entries, query]);

  React.useEffect(() => {
    if (open) {
      setQuery("");
      setActiveIndex(0);
    }
  }, [open]);

  React.useEffect(() => {
    setActiveIndex(0);
  }, [query]);

  const select = React.useCallback((entry: CommandEntry | undefined) => {
    entry?.onSelect();
  }, []);

  function onKeyDown(e: React.KeyboardEvent) {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIndex((i) => Math.min(i + 1, filtered.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((i) => Math.max(i - 1, 0));
    } else if (e.key === "Home") {
      e.preventDefault();
      setActiveIndex(0);
    } else if (e.key === "End") {
      e.preventDefault();
      setActiveIndex(Math.max(filtered.length - 1, 0));
    } else if (e.key === "Enter") {
      e.preventDefault();
      select(filtered[activeIndex]);
    }
  }

  React.useEffect(() => {
    const node = listRef.current?.querySelector<HTMLElement>(
      `[data-index="${activeIndex}"]`,
    );
    node?.scrollIntoView({ block: "nearest" });
  }, [activeIndex]);

  let renderedGroup = "";

  const activeId = filtered[activeIndex]
    ? `${listId}-${filtered[activeIndex].id}`
    : undefined;

  return (
    <DialogPrimitive.Root open={open} onOpenChange={onOpenChange}>
      <DialogPrimitive.Portal>
        <DialogPrimitive.Overlay className="fixed inset-0 z-50 bg-scrim data-[state=closed]:animate-fade-out data-[state=open]:animate-fade-in" />
        <DialogPrimitive.Content
          onKeyDown={onKeyDown}
          className="fixed top-[10vh] left-[50%] z-50 flex w-[calc(100vw-1.5rem)] max-w-[600px] translate-x-[-50%] flex-col overflow-hidden rounded-lg border border-border-strong bg-popover text-popover-foreground outline-hidden data-[state=closed]:animate-fade-out data-[state=open]:animate-enter"
        >
          <DialogPrimitive.Title className="sr-only">
            Command palette
          </DialogPrimitive.Title>
          <DialogPrimitive.Description className="sr-only">
            Search pages, actions, agents, and recent conversations
          </DialogPrimitive.Description>

          <div className="relative mx-4 mt-4 mb-2 flex h-10 items-center gap-2 rounded-md border border-neutral-stroke1 border-b-neutral-fg3 bg-card px-3 after:pointer-events-none after:absolute after:inset-x-0 after:-bottom-px after:h-0.5 after:origin-center after:scale-x-0 after:rounded-b-md after:bg-primary after:transition-transform after:duration-150 after:ease-fluent focus-within:after:scale-x-100 motion-reduce:after:transition-none">
            <Search
              strokeWidth={1.5}
              className="size-5 shrink-0 text-neutral-fg3"
            />
            <input
              autoFocus
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search pages, actions, agents"
              aria-label="Search pages, actions, agents, and conversations"
              role="combobox"
              aria-expanded
              aria-controls={listId}
              aria-activedescendant={activeId}
              aria-autocomplete="list"
              className="h-full w-full bg-transparent text-body text-foreground outline-hidden placeholder:text-neutral-fg3"
            />
            <Kbd>Esc</Kbd>
          </div>

          <ul
            id={listId}
            ref={listRef}
            role="listbox"
            aria-label="Results"
            className="max-h-[min(60vh,440px)] scrollbar-thin overflow-y-auto px-2 pb-2"
          >
            {filtered.length === 0 ? (
              <li className="flex flex-col items-center gap-1 px-3 py-10 text-center">
                <Search
                  strokeWidth={1.5}
                  className="mb-1 size-6 text-neutral-fg3"
                />
                <span className="text-body font-semibold text-foreground">
                  No results for &ldquo;{query.trim()}&rdquo;
                </span>
                <span className="text-caption text-muted-foreground">
                  Try a page name, an agent, or an action.
                </span>
              </li>
            ) : (
              filtered.map((entry, index) => {
                const Icon = entry.icon;
                const showGroup = entry.group !== renderedGroup;
                renderedGroup = entry.group;
                const active = index === activeIndex;
                return (
                  <React.Fragment key={entry.id}>
                    {showGroup ? (
                      <li
                        role="presentation"
                        className="flex h-8 items-end px-2 pb-1 text-caption font-semibold text-neutral-fg3 first:h-6"
                      >
                        {entry.group}
                      </li>
                    ) : null}
                    <li
                      id={`${listId}-${entry.id}`}
                      role="option"
                      aria-selected={active}
                      data-index={index}
                      onMouseMove={() => {
                        if (!active) setActiveIndex(index);
                      }}
                      onClick={() => select(entry)}
                      className={clsx(
                        "relative flex min-h-10 cursor-pointer items-center gap-3 rounded-md px-2 py-1.5 text-body text-foreground transition-colors duration-100 ease-fluent",
                        active ? "bg-subtle-hover" : "bg-transparent",
                      )}
                    >
                      <Icon
                        aria-hidden
                        strokeWidth={1.5}
                        className={cn(
                          "size-5 shrink-0 transition-colors duration-100",
                          active ? "text-brand-foreground" : "text-neutral-fg3",
                        )}
                      />
                      <span className="flex min-w-0 flex-1 flex-col">
                        <span className="truncate">{entry.label}</span>
                        {entry.description ? (
                          <span className="truncate text-caption text-neutral-fg3">
                            {entry.description}
                          </span>
                        ) : null}
                      </span>
                      {entry.shortcut ? <Kbd>{entry.shortcut}</Kbd> : null}
                      {active ? (
                        <CornerDownLeft
                          strokeWidth={1.5}
                          className="size-4 shrink-0 text-neutral-fg3"
                        />
                      ) : null}
                    </li>
                  </React.Fragment>
                );
              })
            )}
          </ul>

          <div className="hidden items-center gap-4 px-4 py-2 text-caption text-neutral-fg3 hairline-t sm:flex">
            <span className="flex items-center gap-1.5">
              <Kbd>
                <ArrowUp className="size-3" />
              </Kbd>
              <Kbd>
                <ArrowDown className="size-3" />
              </Kbd>
              Navigate
            </span>
            <span className="flex items-center gap-1.5">
              <Kbd>
                <CornerDownLeft className="size-3" />
              </Kbd>
              Open
            </span>
            <span className="ml-auto flex items-center gap-1.5">
              <Kbd>{modKey === "Ctrl" ? "Ctrl K" : "⌘K"}</Kbd>
              Toggle
            </span>
          </div>
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  );
}
