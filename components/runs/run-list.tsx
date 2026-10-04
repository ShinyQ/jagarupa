"use client";

import { useLocale, useTranslations } from "next-intl";
import Link from "next/link";

import { ChevronRight } from "lucide-react";

import { ICON_STROKE } from "@/components/ui/icon-stroke";
import type { Run } from "@/lib/actions/runs/runs.types";
import { formatDate, formatDateTime } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";

import {
  channelPlatforms,
  isCampaignKind,
  runHref,
  runKindKey,
  systemDoneKey,
} from "./run-kind-label";
import { RunResultBadge } from "./run-status-badge";
import { RunThumb } from "./run-thumb";

export { RunKindTile, RunThumb } from "./run-thumb";

export type RunListLayout = "rows" | "grid" | "table";

/** Seller-facing name of a run: the product for promos, a plain label for system work. */
export function useRunText() {
  const t = useTranslations("runs");
  const tRoot = useTranslations();
  return {
    title: (run: Run): string => {
      const kind = t(`kind.${runKindKey(run.kind)}`);
      if (isCampaignKind(run.kind)) return run.title || kind;
      const done = systemDoneKey(run.kind);
      return done && run.state === "succeeded" ? t(`done.${done}`) : kind;
    },
    kind: (run: Run) => t(`kind.${runKindKey(run.kind)}`),
    occasion: (run: Run) => {
      const key = `studio.occasions.${run.occasion}`;
      return run.occasion && run.occasion !== "none" && tRoot.has(key) ? tRoot(key) : null;
    },
  };
}

function creditsUsed(run: Run): number | null {
  const c = run.credits;
  if (!c) return null;
  return c.actual ?? c.reserved ?? c.estimated ?? null;
}

/**
 * Tappable runs led by their hero image (or the kind tile). Promos open the
 * Studio result, other runs their run details.
 *   rows   tile-led rows (compact lists).
 *   grid   photo cards from `sm` up (4 across on desktop), for the home.
 *   table  History: cards on phones, a full-width table from `lg` with
 *          occasion, channels, verdict, credits and date.
 */
export function RunList({ runs, layout = "rows" }: { runs: Run[]; layout?: RunListLayout }) {
  if (layout === "table") return <RunTable runs={runs} />;
  return <RunCards runs={runs} grid={layout === "grid"} />;
}

function RunCards({ runs, grid }: { runs: Run[]; grid: boolean }) {
  const t = useTranslations("runs");
  const text = useRunText();
  const rawLocale = useLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;

  return (
    <ul
      className={cn(
        grid ? "grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4" : "flex flex-col gap-2",
      )}
    >
      {runs.map((run) => {
        const title = text.title(run);
        return (
          <li key={run.runId} className="min-w-0">
            <Link
              href={runHref(run)}
              aria-label={t("open", { kind: title })}
              className={cn(
                "group flex h-full items-center gap-3 rounded-lg border border-neutral-stroke2 bg-card p-2 pr-3 outline-hidden focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none hover:bg-subtle-hover active:bg-subtle-pressed",
                grid && "sm:flex-col sm:items-stretch sm:gap-3 sm:p-2 sm:pr-2",
              )}
            >
              <RunThumb
                kind={run.kind}
                src={run.heroThumbUrl}
                className={cn("w-16", grid && "sm:w-full")}
              />
              <div className={cn("flex min-w-0 flex-1 flex-col gap-1", grid && "sm:px-1 sm:pb-1")}>
                <p className="truncate text-body font-semibold text-neutral-fg1">{title}</p>
                <p className="truncate text-caption text-neutral-fg3">
                  {t("startedAt", { time: formatDateTime(run.createdAt, locale) })}
                </p>
                <span className={cn("hidden", grid && "sm:mt-1 sm:flex")}>
                  <RunResultBadge run={run} />
                </span>
              </div>
              <span className={cn("flex shrink-0 items-center gap-2", grid && "sm:hidden")}>
                <RunResultBadge run={run} />
                <ChevronRight aria-hidden strokeWidth={ICON_STROKE} className="size-4 text-neutral-fg3" />
              </span>
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

const TABLE_COLS =
  "lg:grid lg:grid-cols-[4rem_minmax(0,2.4fr)_minmax(0,1.3fr)_minmax(0,1.7fr)_9rem_4.5rem_7.5rem_1rem] lg:gap-x-5";

function RunTable({ runs }: { runs: Run[] }) {
  const t = useTranslations("runs");
  const text = useRunText();
  const rawLocale = useLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;

  return (
    <div className="lg:overflow-hidden lg:rounded-lg lg:border lg:border-neutral-stroke2 lg:bg-card">
      <div
        aria-hidden
        className={cn(
          "hidden items-center border-b border-neutral-stroke2 bg-neutral-bg2 px-4 py-2.5 text-caption font-semibold text-neutral-fg2",
          TABLE_COLS,
        )}
      >
        <span />
        <span>{t("table.name")}</span>
        <span>{t("table.occasion")}</span>
        <span>{t("table.channels")}</span>
        <span>{t("table.result")}</span>
        <span className="text-right">{t("table.credits")}</span>
        <span>{t("table.date")}</span>
        <span />
      </div>
      <ul className="flex flex-col gap-2 lg:gap-0 lg:divide-y lg:divide-neutral-stroke2">
        {runs.map((run, index) => {
          const title = text.title(run);
          const campaign = isCampaignKind(run.kind);
          const occasion = text.occasion(run);
          const platforms = channelPlatforms(run.channels);
          const credits = creditsUsed(run);
          const date = formatDate(run.createdAt, locale);
          const subtitle = !campaign
            ? t("systemTag")
            : run.kind === "campaign_replay" && run.title
              ? text.kind(run)
              : null;
          return (
            <li key={run.runId} className="min-w-0">
              <Link
                href={runHref(run)}
                aria-label={t("open", { kind: title })}
                className={cn(
                  "group flex items-center gap-3 rounded-lg border border-neutral-stroke2 bg-card p-2 pr-3 outline-hidden focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none hover:bg-subtle-hover active:bg-subtle-pressed",
                  "lg:items-center lg:rounded-none lg:border-0 lg:bg-transparent lg:px-4 lg:py-2.5",
                  TABLE_COLS,
                )}
              >
                <RunThumb
                  kind={run.kind}
                  src={run.heroThumbUrl}
                  eager={index < 6}
                  className="w-[72px] lg:w-16"
                />
                <div className="flex min-w-0 flex-1 flex-col gap-1 lg:gap-0.5">
                  <p className="truncate text-body font-semibold text-neutral-fg1">{title}</p>
                  {subtitle ? (
                    <p className="truncate text-caption text-neutral-fg3">{subtitle}</p>
                  ) : null}
                  <p className="truncate text-caption text-neutral-fg2 lg:hidden">
                    {[occasion, date].filter(Boolean).join(" \u00b7 ")}
                  </p>
                  <span className="mt-0.5 flex lg:hidden">
                    <RunResultBadge run={run} />
                  </span>
                </div>
                <span className="hidden min-w-0 truncate text-body text-neutral-fg1 lg:block">
                  {occasion ?? (
                    <span className="text-neutral-fg3">
                      {campaign ? t("table.noOccasion") : t("table.none")}
                    </span>
                  )}
                </span>
                <span className="hidden min-w-0 flex-wrap gap-1 lg:flex">
                  {platforms.length === 0 ? (
                    <span className="text-body text-neutral-fg3">{t("table.none")}</span>
                  ) : (
                    <>
                      {platforms.slice(0, 2).map((name) => (
                        <span
                          key={name}
                          className="inline-flex h-6 max-w-full items-center truncate rounded-full bg-neutral-bg3 px-2 text-caption font-semibold text-neutral-fg2"
                        >
                          {name}
                        </span>
                      ))}
                      {platforms.length > 2 ? (
                        <span
                          title={platforms.slice(2).join(", ")}
                          className="inline-flex h-6 items-center rounded-full px-1 text-caption font-semibold text-neutral-fg3"
                        >
                          {`+${platforms.length - 2}`}
                        </span>
                      ) : null}
                    </>
                  )}
                </span>
                <span className="hidden lg:flex">
                  <RunResultBadge run={run} />
                </span>
                <span className="hidden text-right text-body text-neutral-fg1 metric lg:block">
                  {credits ?? <span className="text-neutral-fg3">{t("table.none")}</span>}
                </span>
                <time
                  dateTime={run.createdAt}
                  className="hidden truncate text-body text-neutral-fg2 lg:block"
                >
                  {date}
                </time>
                <ChevronRight
                  aria-hidden
                  strokeWidth={ICON_STROKE}
                  className="size-4 shrink-0 text-neutral-fg3 transition-transform duration-150 ease-jr group-hover:translate-x-0.5 motion-reduce:transition-none"
                />
              </Link>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
