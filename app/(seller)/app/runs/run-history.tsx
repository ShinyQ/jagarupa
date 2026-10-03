"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";

import { RunList } from "@/components/runs/run-list";
import type { Run, RunState } from "@/lib/actions/runs/runs.types";
import { cn } from "@/lib/utils";

const STATE_ORDER: RunState[] = ["running", "queued", "succeeded", "blocked", "failed", "cancelled"];

/** History list with status chips; filters the already loaded runs (no extra fetch). */
export function RunHistory({ runs }: { runs: Run[] }) {
  const t = useTranslations("runs");
  const [filter, setFilter] = useState<RunState | "all">("all");
  const counts = new Map<RunState, number>();
  for (const run of runs) counts.set(run.state, (counts.get(run.state) ?? 0) + 1);
  const states = STATE_ORDER.filter((state) => counts.has(state));
  const active = filter !== "all" && counts.has(filter) ? filter : "all";
  const shown = active === "all" ? runs : runs.filter((run) => run.state === active);

  const chip = (value: RunState | "all", label: string, count: number) => {
    const selected = active === value;
    return (
      <button
        key={value}
        type="button"
        aria-pressed={selected}
        onClick={() => setFilter(value)}
        className={cn(
          "inline-flex h-11 shrink-0 items-center gap-2 rounded-full px-4 text-body font-semibold focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none",
          selected
            ? "bg-brand-subtle text-brand-subtle-foreground"
            : "bg-neutral-bg3 text-neutral-fg2 hover:bg-neutral-bg4 hover:text-neutral-fg1 active:bg-neutral-bg5",
        )}
      >
        {label}
        <span className="text-caption font-semibold metric opacity-80">{count}</span>
      </button>
    );
  };

  return (
    <div className="flex flex-col gap-4">
      {states.length > 1 ? (
        <div
          role="group"
          aria-label={t("filter.label")}
          className="scrollbar-none -mx-4 flex gap-2 overflow-x-auto px-4 md:mx-0 md:flex-wrap md:px-0"
        >
          {chip("all", t("filter.all"), runs.length)}
          {states.map((state) => chip(state, t(`state.${state}`), counts.get(state) ?? 0))}
        </div>
      ) : null}
      <RunList runs={shown} />
    </div>
  );
}
