"use client";

import { useLocale, useTranslations } from "next-intl";
import Link from "next/link";

import {
  ChevronRight,
  FlaskConical,
  Images,
  type LucideIcon,
  Megaphone,
  Palette,
  Repeat,
  ScanSearch,
  Workflow,
} from "lucide-react";

import type { Run } from "@/lib/actions/runs/runs.types";
import { formatDateTime } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";

import { type RunKindKey, runKindKey } from "./run-kind-label";
import { RunStatusBadge } from "./run-status-badge";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const KIND_ICON: Record<RunKindKey, LucideIcon> = {
  self_test: FlaskConical,
  library_ingest: Images,
  brand_kit: Palette,
  image_probe: ScanSearch,
  campaign: Megaphone,
  campaign_replay: Repeat,
  unknown: Workflow,
};

/** Square tile that leads each run (runs carry no thumbnail, so the kind icon stands in). */
export function RunKindTile({ kind, className }: { kind: string; className?: string }) {
  const Icon = KIND_ICON[runKindKey(kind)];
  return (
    <span
      aria-hidden
      className={cn(
        "flex shrink-0 items-center justify-center rounded-lg bg-neutral-bg3 text-neutral-fg2",
        className,
      )}
    >
      <Icon strokeWidth={ICON_STROKE} className="size-6" />
    </span>
  );
}

/**
 * Tappable runs; each opens the run timeline. `rows` (default) is a list of
 * tile-led rows; `grid` turns into photo-style cards from `sm` up (4 across
 * on desktop) for the home "Recent results".
 */
export function RunList({ runs, layout = "rows" }: { runs: Run[]; layout?: "rows" | "grid" }) {
  const t = useTranslations("runs");
  const rawLocale = useLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;
  const grid = layout === "grid";

  return (
    <ul
      className={cn(
        grid
          ? "grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4"
          : "flex flex-col gap-2",
      )}
    >
      {runs.map((run) => {
        const kind = t(`kind.${runKindKey(run.kind)}`);
        return (
          <li key={run.runId} className="min-w-0">
            <Link
              href={`/app/runs/${run.runId}`}
              aria-label={t("open", { kind })}
              className={cn(
                "group flex h-full items-center gap-3 rounded-lg border border-neutral-stroke2 bg-card p-2 pr-3 outline-hidden focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none hover:bg-subtle-hover active:bg-subtle-pressed",
                grid && "sm:flex-col sm:items-stretch sm:gap-3 sm:p-2 sm:pr-2",
              )}
            >
              <RunKindTile kind={run.kind} className={cn("size-16", grid && "sm:aspect-[4/3] sm:size-auto sm:w-full")} />
              <div className={cn("flex min-w-0 flex-1 flex-col gap-1", grid && "sm:px-1 sm:pb-1")}>
                <p className="truncate text-body font-semibold text-neutral-fg1">{kind}</p>
                <p className="truncate text-caption text-neutral-fg3">
                  {t("startedAt", {
                    time: formatDateTime(run.createdAt, locale),
                  })}
                </p>
                <span className={cn("hidden", grid && "sm:mt-1 sm:flex")}>
                  <RunStatusBadge state={run.state} />
                </span>
              </div>
              <span className={cn("flex shrink-0 items-center gap-2", grid && "sm:hidden")}>
                <RunStatusBadge state={run.state} />
                <ChevronRight aria-hidden strokeWidth={ICON_STROKE} className="size-4 text-neutral-fg3" />
              </span>
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
