"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";

import { History, Megaphone, Plus } from "lucide-react";

import { isCampaignKind } from "@/components/runs/run-kind-label";
import { RunList } from "@/components/runs/run-list";
import { buttonVariants } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import type { Run, RunState } from "@/lib/actions/runs/runs.types";
import { STUDIO_HREF } from "@/lib/nav/seller-menu";
import { cn } from "@/lib/utils";

const STATE_ORDER: RunState[] = ["running", "queued", "succeeded", "blocked", "failed", "cancelled"];

type Segment = "promos" | "all";
const SEGMENTS: Segment[] = ["promos", "all"];

/**
 * History: "Promos | All activity" segments plus status chips. Filters the
 * already loaded runs (no extra fetch).
 */
export function RunHistory({ runs }: { runs: Run[] }) {
  const t = useTranslations("runs");
  const [segment, setSegment] = useState<Segment>("promos");
  const [filter, setFilter] = useState<RunState | "all">("all");

  const promos = runs.filter((run) => isCampaignKind(run.kind));
  const inSegment = segment === "promos" ? promos : runs;
  const counts = new Map<RunState, number>();
  for (const run of inSegment) counts.set(run.state, (counts.get(run.state) ?? 0) + 1);
  const states = STATE_ORDER.filter((state) => counts.has(state));
  const active = filter !== "all" && counts.has(filter) ? filter : "all";
  const shown = active === "all" ? inSegment : inSegment.filter((run) => run.state === active);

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
      <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
        <div
          role="radiogroup"
          aria-label={t("segment.label")}
          className="inline-flex w-full gap-1 self-start rounded-md bg-neutral-bg3 p-1 md:w-auto"
        >
          {SEGMENTS.map((value) => {
            const checked = value === segment;
            const count = value === "promos" ? promos.length : runs.length;
            return (
              <button
                key={value}
                type="button"
                role="radio"
                aria-checked={checked}
                onClick={() => {
                  setSegment(value);
                  setFilter("all");
                }}
                className={cn(
                  "inline-flex min-h-11 flex-1 items-center justify-center gap-2 rounded-[10px] px-4 text-body focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none md:flex-none",
                  checked
                    ? "bg-card font-semibold text-neutral-fg1"
                    : "text-neutral-fg2 hover:bg-neutral-bg4 hover:text-neutral-fg1 active:bg-neutral-bg5",
                )}
              >
                {t(`segment.${value}`)}
                <span className="text-caption font-semibold metric text-neutral-fg3">{count}</span>
              </button>
            );
          })}
        </div>
        {states.length > 1 ? (
          <div
            role="group"
            aria-label={t("filter.label")}
            className="scrollbar-none -mx-4 flex gap-2 overflow-x-auto px-4 md:mx-0 md:flex-wrap md:justify-end md:px-0"
          >
            {chip("all", t("filter.all"), inSegment.length)}
            {states.map((state) => chip(state, t(`state.${state}`), counts.get(state) ?? 0))}
          </div>
        ) : null}
      </div>
      {shown.length > 0 ? (
        <RunList runs={shown} layout="table" />
      ) : segment === "promos" ? (
        <EmptyState
          icon={Megaphone}
          title={t("empty.promosTitle")}
          description={runs.length > 0 ? t("empty.promosBodyOther") : t("empty.promosBody")}
          action={
            <Link href={STUDIO_HREF} className={buttonVariants({ size: "lg" })}>
              <Plus aria-hidden />
              {t("empty.promosCta")}
            </Link>
          }
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      ) : (
        <EmptyState
          icon={History}
          title={t("emptyTitle")}
          description={t("emptyBody")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      )}
    </div>
  );
}
