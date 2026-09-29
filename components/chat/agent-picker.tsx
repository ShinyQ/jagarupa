"use client";

import { AlertCircle, Bot, Check, ChevronDown, RefreshCw } from "lucide-react";

import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useAgents } from "@/lib/chat/agent-context";
import type { AgentSummary } from "@/lib/chat/agents";
import { cn } from "@/lib/utils";

// Deterministic palette: picks a color class pair from the agent's name.
// Tailwind-safe static strings so JIT keeps them.
const AVATAR_PALETTE: Array<{ bg: string; text: string; ring: string }> = [
  {
    bg: "bg-blue-500/15",
    text: "text-blue-600 dark:text-blue-400",
    ring: "ring-blue-500/30",
  },
  {
    bg: "bg-emerald-500/15",
    text: "text-emerald-600 dark:text-emerald-400",
    ring: "ring-emerald-500/30",
  },
  {
    bg: "bg-violet-500/15",
    text: "text-violet-600 dark:text-violet-400",
    ring: "ring-violet-500/30",
  },
  {
    bg: "bg-amber-500/15",
    text: "text-amber-600 dark:text-amber-400",
    ring: "ring-amber-500/30",
  },
  {
    bg: "bg-rose-500/15",
    text: "text-rose-600 dark:text-rose-400",
    ring: "ring-rose-500/30",
  },
  {
    bg: "bg-cyan-500/15",
    text: "text-cyan-600 dark:text-cyan-400",
    ring: "ring-cyan-500/30",
  },
  {
    bg: "bg-fuchsia-500/15",
    text: "text-fuchsia-600 dark:text-fuchsia-400",
    ring: "ring-fuchsia-500/30",
  },
  {
    bg: "bg-orange-500/15",
    text: "text-orange-600 dark:text-orange-400",
    ring: "ring-orange-500/30",
  },
];

function hashString(input: string): number {
  let h = 0;
  for (let i = 0; i < input.length; i++) {
    h = (h << 5) - h + input.charCodeAt(i);
    h |= 0;
  }
  return Math.abs(h);
}

function getPalette(name: string) {
  return AVATAR_PALETTE[hashString(name) % AVATAR_PALETTE.length];
}

function getInitial(agent: AgentSummary): string {
  const source = agent.displayName ?? agent.name;
  const trimmed = source.trim();
  if (!trimmed) return "?";
  return trimmed[0].toUpperCase();
}

export function AgentAvatar({
  agent,
  size = "md",
  className,
}: {
  agent: AgentSummary;
  size?: "sm" | "md" | "lg";
  className?: string;
}) {
  const palette = getPalette(agent.name);
  const dims =
    size === "sm"
      ? "size-5 text-[10px]"
      : size === "lg"
        ? "size-9 text-body"
        : "size-7 text-caption";
  return (
    <span
      aria-hidden
      className={cn(
        "inline-flex shrink-0 items-center justify-center rounded-full font-semibold ring-1 ring-inset",
        dims,
        palette.bg,
        palette.text,
        palette.ring,
        className,
      )}
    >
      {getInitial(agent)}
    </span>
  );
}

export function AgentPicker({ className }: { className?: string }) {
  const { agents, selectedAgent, selectAgent, isLoading, error } = useAgents();

  if (error) {
    return (
      <div className={cn("flex items-center", className)}>
        <div
          role="alert"
          className="flex h-8 items-center gap-2 rounded-md border border-status-danger-border bg-status-danger-bg px-2.5 text-caption text-status-danger-fg"
        >
          <AlertCircle className="size-4" strokeWidth={1.5} />
          <span className="hidden sm:inline">Failed to load agents</span>
          <button
            type="button"
            onClick={() => {
              if (typeof window !== "undefined") window.location.reload();
            }}
            className="inline-flex h-6 items-center gap-1 rounded-sm px-1.5 font-semibold focus-ring transition-colors duration-100 hover:bg-subtle-hover"
          >
            <RefreshCw className="size-3.5" strokeWidth={1.5} />
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (isLoading) {
    return (
      <div className={cn("flex items-center", className)}>
        <div className="flex h-8 w-44 items-center gap-2 rounded-md border border-neutral-stroke1 bg-card px-2 sm:w-64">
          <Skeleton className="size-5 rounded-full" />
          <Skeleton className="h-3 flex-1" />
          <ChevronDown
            className="size-4 shrink-0 text-muted-foreground"
            strokeWidth={1.5}
          />
        </div>
      </div>
    );
  }

  if (agents.length === 0) {
    return (
      <div className={cn("flex items-center", className)}>
        <div className="flex h-8 items-center gap-2 rounded-md border border-neutral-stroke1 px-2.5 text-caption text-muted-foreground">
          <Bot className="size-4" strokeWidth={1.5} />
          <span>No agents available</span>
        </div>
      </div>
    );
  }

  const active = agents.find((a) => a.name === selectedAgent) ?? null;

  return (
    <div className={cn("flex items-center", className)}>
      <Select
        value={selectedAgent ?? undefined}
        onValueChange={(value) => selectAgent(value)}
      >
        <SelectTrigger
          aria-label={
            active
              ? `Active agent: ${active.displayName ?? active.name}. Click to switch agent.`
              : "Select an agent"
          }
          className="h-8 w-auto max-w-[60vw] min-w-44 sm:w-64 sm:max-w-none"
        >
          <div className="flex min-w-0 flex-1 items-center gap-2 text-left">
            {active ? (
              <AgentAvatar agent={active} size="sm" />
            ) : (
              <Bot
                className="size-4 shrink-0 text-muted-foreground"
                strokeWidth={1.5}
              />
            )}
            <span className="truncate text-body text-foreground">
              {active ? (active.displayName ?? active.name) : "Select agent"}
            </span>
          </div>
        </SelectTrigger>
        <SelectContent
          align="end"
          className="w-[min(22rem,calc(100vw-1.5rem))] p-1"
        >
          <div className="px-2 pt-1.5 pb-1 text-caption font-semibold text-muted-foreground">
            Agents
          </div>
          {agents.map((agent) => {
            const isActive = agent.name === selectedAgent;
            return (
              <SelectItem
                key={agent.name}
                value={agent.name}
                // Override default padding: we render our own layout with avatar on left
                className={cn(
                  "my-0.5 items-start gap-2.5 rounded-sm py-2 pr-2 pl-2 data-[state=checked]:bg-subtle-selected",
                  // Hide the default left-aligned checkmark indicator; we render our own "Active" pill
                  "[&>span:first-child]:hidden",
                )}
              >
                <div className="flex w-full min-w-0 items-start gap-2.5">
                  <AgentAvatar agent={agent} className="mt-0.5" />
                  <div className="flex min-w-0 flex-1 flex-col gap-0.5">
                    <div className="flex items-center gap-1.5">
                      <span className="truncate text-body font-semibold text-foreground">
                        {agent.displayName ?? agent.name}
                      </span>
                      {isActive ? (
                        <span className="inline-flex shrink-0 items-center gap-1 rounded-sm bg-brand-subtle px-1.5 py-0.5 text-caption text-brand-subtle-foreground">
                          <Check className="size-3" strokeWidth={2} />
                          Active
                        </span>
                      ) : null}
                    </div>
                    {agent.description ? (
                      <span className="line-clamp-2 text-caption whitespace-normal text-muted-foreground">
                        {agent.description}
                      </span>
                    ) : null}
                  </div>
                </div>
              </SelectItem>
            );
          })}
        </SelectContent>
      </Select>
    </div>
  );
}
