"use client";

import { useLocale, useTranslations } from "next-intl";
import Link from "next/link";

import { ChevronRight } from "lucide-react";

import type { Run } from "@/lib/actions/runs/runs.types";
import { formatDateTime } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";

import { runKindKey } from "./run-kind-label";
import { RunStatusBadge } from "./run-status-badge";

/** Tappable list of runs; each row opens the run timeline. */
export function RunList({ runs }: { runs: Run[] }) {
  const t = useTranslations("runs");
  const rawLocale = useLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;

  return (
    <ul className="divide-y divide-neutral-stroke2 overflow-hidden rounded-lg border border-neutral-stroke2 bg-card">
      {runs.map((run) => {
        const kind = t(`kind.${runKindKey(run.kind)}`);
        return (
          <li key={run.runId}>
            <Link
              href={`/app/runs/${run.runId}`}
              aria-label={t("open", { kind })}
              className="flex min-h-14 items-center gap-3 px-4 py-2 outline-hidden focus-ring transition-colors duration-150 ease-fluent motion-reduce:transition-none hover:bg-subtle-hover active:bg-subtle-pressed"
            >
              <div className="min-w-0 flex-1">
                <p className="truncate text-body font-semibold text-neutral-fg1">
                  {kind}
                </p>
                <p className="truncate text-caption text-neutral-fg3">
                  {t("startedAt", {
                    time: formatDateTime(run.createdAt, locale),
                  })}
                </p>
              </div>
              <RunStatusBadge state={run.state} />
              <ChevronRight
                aria-hidden
                strokeWidth={1.5}
                className="size-4 shrink-0 text-neutral-fg3"
              />
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
