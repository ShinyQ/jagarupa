import { getLocale, getTranslations } from "next-intl/server";
import Link from "next/link";

import { ChevronRight, Megaphone, Plus } from "lucide-react";

import { Badge, type BadgeColor } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import type { Run } from "@/lib/actions/runs/runs.types";
import { formatDate } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import { RUNS_HREF, STUDIO_HREF } from "@/lib/nav/seller-menu";
import { cn } from "@/lib/utils";

const VERDICT_COLOR: Record<NonNullable<Run["verdictStatus"]>, BadgeColor> = {
  passed: "success",
  review: "warning",
  blocked: "danger",
  approved: "success",
};

const STATE_COLOR: Record<Run["state"], BadgeColor> = {
  queued: "neutral",
  running: "brand",
  succeeded: "success",
  failed: "danger",
  blocked: "danger",
  cancelled: "neutral",
};

/** Mobile shows 3 cards in a snap scroller; desktop shows up to 6 as a 3x2 grid. */
const MOBILE_COUNT = 3;

/**
 * Home "Recent results": promo runs only, as 4:5 photo cards (the run's hero
 * image, or the product cover while it has none) with the product, occasion,
 * verdict and date. Empty shops get one friendly card that starts a promo.
 */
export async function RecentPromos({
  runs,
  covers,
}: {
  runs: Run[];
  covers: Map<string, string>;
}) {
  const t = await getTranslations("seller.home");
  const tr = await getTranslations("runs");
  const root = await getTranslations();
  const rawLocale = await getLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;

  return (
    <section aria-labelledby="recent-promos" className="flex min-w-0 flex-col gap-3">
      <div className="flex items-center justify-between gap-2">
        <h2 id="recent-promos" className="text-title3 text-neutral-fg1">
          {t("recentRuns")}
        </h2>
        {runs.length > 0 ? (
          <Link
            href={RUNS_HREF}
            className="inline-flex min-h-11 items-center gap-1 rounded-md px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
          >
            {t("viewAll")}
            <ChevronRight aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
          </Link>
        ) : null}
      </div>

      {runs.length === 0 ? (
        <div className="flex flex-col items-start gap-3 rounded-lg border border-neutral-stroke2 bg-card p-5 sm:flex-row sm:items-center sm:p-6">
          <span className="flex size-12 shrink-0 items-center justify-center rounded-lg bg-tone-brand-bg text-tone-brand-fg">
            <Megaphone aria-hidden strokeWidth={ICON_STROKE} className="size-6" />
          </span>
          <div className="flex min-w-0 flex-1 flex-col gap-0.5">
            <p className="text-subtitle font-semibold text-neutral-fg1">{t("recent.emptyTitle")}</p>
            <p className="text-body text-neutral-fg2">{t("recent.emptyBody")}</p>
          </div>
          <Link href={STUDIO_HREF} className={buttonVariants({ className: "min-h-11" })}>
            <Plus aria-hidden />
            {t("recent.emptyAction")}
          </Link>
        </div>
      ) : (
        <ul className="-mx-4 flex snap-x snap-mandatory scroll-px-4 gap-3 overflow-x-auto px-4 pb-1 stagger-in md:mx-0 md:grid md:grid-cols-3 md:overflow-visible md:px-0 md:pb-0">
          {runs.map((run, index) => {
            const kind = tr(`kind.${run.kind === "campaign_replay" ? "campaign_replay" : "campaign"}`);
            const title = run.title?.trim() || kind;
            const src = run.heroThumbUrl ?? (run.title ? covers.get(run.title) : undefined) ?? null;
            const occasionKey = `studio.occasions.${run.occasion}`;
            const occasion =
              run.occasion && run.occasion !== "none" && root.has(occasionKey) ? root(occasionKey) : null;
            const status = run.verdictStatus
              ? { color: VERDICT_COLOR[run.verdictStatus], label: t(`recent.verdict.${run.verdictStatus}`) }
              : { color: STATE_COLOR[run.state] ?? "neutral", label: tr(`state.${run.state}`) };
            return (
              <li
                key={run.runId}
                className={cn(
                  "w-[60%] min-w-0 shrink-0 snap-start sm:w-[40%] md:w-auto",
                  index >= MOBILE_COUNT && "hidden md:block",
                )}
              >
                <Link
                  href={`/app/runs/${run.runId}`}
                  aria-label={tr("open", { kind: title })}
                  className="group flex h-full flex-col overflow-hidden rounded-lg border border-neutral-stroke2 bg-card outline-hidden focus-ring transition-colors duration-150 ease-jr hover:border-border-strong active:bg-subtle-pressed motion-reduce:transition-none"
                >
                  <span className="relative block aspect-[4/5] w-full overflow-hidden bg-neutral-bg3">
                    {src ? (
                      // Read links are short-lived signed URLs; next/image would cache them.
                      <img
                        src={src}
                        alt=""
                        loading="lazy"
                        decoding="async"
                        referrerPolicy="no-referrer"
                        className="size-full object-cover text-transparent"
                      />
                    ) : (
                      <span className="flex size-full items-center justify-center text-neutral-fg3">
                        <Megaphone aria-hidden strokeWidth={ICON_STROKE} className="size-8" />
                      </span>
                    )}
                    <span className="absolute top-2 left-2">
                      <Badge appearance="filled" color={status.color} size="lg">
                        {status.label}
                      </Badge>
                    </span>
                  </span>
                  <span className="flex min-w-0 flex-col gap-1.5 p-3">
                    <span className="truncate text-subtitle font-semibold text-neutral-fg1">{title}</span>
                    <span className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1">
                      {occasion ? (
                        <Badge appearance="tint" color="neutral" className="max-w-full truncate">
                          {occasion}
                        </Badge>
                      ) : null}
                      <span className="text-caption text-neutral-fg3">{formatDate(run.createdAt, locale)}</span>
                    </span>
                  </span>
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
