import { getLocale, getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowRight, ChevronRight } from "lucide-react";

import { runKindKey } from "@/components/runs/run-kind-label";
import { RunKindTile } from "@/components/runs/run-list";
import { RunStatusBadge } from "@/components/runs/run-status-badge";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import type { Run } from "@/lib/actions/runs/runs.types";
import { formatDateTime } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";

/** "Continue" row on the Home for the run still in progress. */
export async function ContinueCard({ run }: { run: Run }) {
  const t = await getTranslations("seller.home");
  const tr = await getTranslations("runs");
  const rawLocale = await getLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;
  const kind = tr(`kind.${runKindKey(run.kind)}`);
  const title = run.title?.trim() || kind;

  return (
    <section aria-labelledby="home-continue" className="flex flex-col gap-3">
      <h2 id="home-continue" className="text-title3 text-neutral-fg1">
        {t("continueTitle")}
      </h2>
      <Link
        href={`/app/runs/${run.runId}`}
        aria-label={tr("open", { kind: title })}
        className="group flex items-center gap-4 rounded-lg border border-neutral-stroke2 bg-card p-3 outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed motion-reduce:transition-none sm:p-4"
      >
        {run.heroThumbUrl ? (
          // Read links are short-lived signed URLs; next/image would cache them.
          <img
            src={run.heroThumbUrl}
            alt=""
            loading="lazy"
            decoding="async"
            referrerPolicy="no-referrer"
            className="aspect-[4/5] w-16 shrink-0 rounded-md bg-neutral-bg3 object-cover text-transparent"
          />
        ) : (
          <RunKindTile kind={run.kind} className="size-16" />
        )}
        <span className="flex min-w-0 flex-1 flex-col gap-1">
          <span className="truncate text-subtitle font-semibold text-neutral-fg1">{title}</span>
          <span className="truncate text-caption text-neutral-fg3">
            {tr("startedAt", { time: formatDateTime(run.createdAt, locale) })}
          </span>
          <span className="flex">
            <RunStatusBadge state={run.state} />
          </span>
        </span>
        <span className="hidden items-center gap-1 text-body font-semibold text-brand-foreground sm:inline-flex">
          {t("continueAction")}
          <ArrowRight aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
        </span>
        <ChevronRight aria-hidden strokeWidth={ICON_STROKE} className="size-5 shrink-0 text-neutral-fg3 sm:hidden" />
      </Link>
    </section>
  );
}
