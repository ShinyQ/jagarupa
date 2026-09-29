import type { ReactNode } from "react";

import { Cpu, Sparkles, Wrench } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import type { AgentDefinition } from "@/lib/agents/types";
import { cn } from "@/lib/utils";

/** Static descriptor for the platform agent that is always available in chat. */
export const BUILT_IN_AGENT: AgentDefinition = {
  id: "builtin:ai-me-assistant",
  name: "ai-me-assistant",
  displayName: "AI-ME Assistant",
  description:
    "The default general-purpose assistant. Always available in chat with the platform tool set.",
  instructions: "",
  tools: [],
  provider: null,
  model: null,
  createdAt: null,
  updatedAt: null,
};

export function agentInitials(label: string) {
  const parts = label
    .trim()
    .split(/[\s_-]+/)
    .filter(Boolean);
  const text =
    parts.length >= 2 ? `${parts[0][0]}${parts[1][0]}` : label.slice(0, 2);
  return text.toUpperCase();
}

export function formatAgentDate(value: string | null) {
  if (!value) return null;
  const d = new Date(value);
  return Number.isNaN(d.getTime())
    ? null
    : d.toLocaleDateString(undefined, { dateStyle: "medium" });
}

/** 40px (or 32px) Fluent icon square used for agent identity. */
export function AgentIcon({
  agent,
  builtIn = false,
  size = "md",
}: {
  agent: AgentDefinition;
  builtIn?: boolean;
  size?: "sm" | "md";
}) {
  return (
    <span
      aria-hidden
      className={cn(
        "flex shrink-0 items-center justify-center rounded-md font-semibold",
        size === "md" ? "size-10 text-body" : "size-8 text-caption",
        builtIn
          ? "bg-primary text-primary-foreground"
          : "bg-brand-subtle text-brand-subtle-foreground",
      )}
    >
      {builtIn ? (
        <Sparkles
          strokeWidth={1.5}
          className={size === "md" ? "size-5" : "size-4"}
        />
      ) : (
        agentInitials(agent.displayName || agent.name)
      )}
    </span>
  );
}

export type AgentCardProps = {
  agent: AgentDefinition;
  builtIn?: boolean;
  /** Overflow menu for custom agents. */
  actions?: ReactNode;
  /** Opens the details drawer. */
  onOpen?: () => void;
};

export function AgentCard({
  agent,
  builtIn = false,
  actions,
  onOpen,
}: AgentCardProps) {
  const label = agent.displayName || agent.name;
  const toolCount = agent.tools?.length ?? 0;
  const updated = formatAgentDate(agent.updatedAt);

  return (
    <Card
      interactive={Boolean(onOpen)}
      className="flex min-h-[188px] min-w-0 flex-col"
    >
      <div className="flex items-start gap-3 p-4 pb-0">
        <AgentIcon agent={agent} builtIn={builtIn} />
        <div className="min-w-0 flex-1">
          <div className="flex min-w-0 items-center gap-2">
            {onOpen ? (
              <button
                type="button"
                onClick={onOpen}
                className="min-w-0 truncate rounded-sm text-left text-subtitle text-neutral-fg1 focus-ring after:absolute after:inset-0 after:rounded-lg"
              >
                {label}
              </button>
            ) : (
              <h3 className="min-w-0 truncate text-subtitle text-neutral-fg1">
                {label}
              </h3>
            )}
            <Badge
              appearance="tint"
              color={builtIn ? "informative" : "brand"}
              className="shrink-0"
            >
              {builtIn ? "Built-in" : "Custom"}
            </Badge>
          </div>
          <p className="truncate font-mono text-caption text-neutral-fg3">
            {agent.name}
          </p>
        </div>
        {actions ? (
          <div className="relative z-10 -mt-1 -mr-1.5">{actions}</div>
        ) : null}
      </div>

      <div className="min-h-16 px-4 py-3">
        <p className="line-clamp-2 text-body text-pretty text-neutral-fg2">
          {agent.description || "No description provided."}
        </p>
      </div>

      <div className="mx-4 mt-auto flex min-w-0 flex-wrap items-center gap-x-4 gap-y-1 py-3 text-caption text-neutral-fg3 hairline-t">
        <span className="inline-flex min-w-0 items-center gap-1">
          <Cpu aria-hidden strokeWidth={1.5} className="size-4 shrink-0" />
          <span className="max-w-[140px] truncate font-mono">
            {agent.model || "default"}
          </span>
        </span>
        <span className="inline-flex items-center gap-1 tabular-nums">
          <Wrench aria-hidden strokeWidth={1.5} className="size-4 shrink-0" />
          {builtIn
            ? "Platform tools"
            : `${toolCount} tool${toolCount === 1 ? "" : "s"}`}
        </span>
        {updated ? (
          <span className="ml-auto tabular-nums">Updated {updated}</span>
        ) : builtIn ? (
          <span className="ml-auto">Read-only</span>
        ) : null}
      </div>
    </Card>
  );
}
