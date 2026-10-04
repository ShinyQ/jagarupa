import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowRight, CalendarDays } from "lucide-react";

import { PlannerEntryCard } from "@/components/planner/planner-entry-card";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { getPlannerCalendar } from "@/lib/actions/planner/get-calendar";
import { PLANNER_HREF, STUDIO_HREF, studioProductHref } from "@/lib/nav/seller-menu";
import { daysBetween, monthOf, occurrenceName } from "@/lib/planner/format";
import { plannerToday } from "@/lib/planner/page-data";
import type { Occurrence } from "@/lib/types/planner";
import { cn } from "@/lib/utils";

import { loadHomeSkus } from "./home-data";

/** The nearest dated moment that is today or still ahead (ongoing moments count). */
function nextMoment(occurrences: Occurrence[], today: string): Occurrence | null {
  return (
    occurrences
      .filter((o) => o.dateStatus !== "unset" && !!o.date && (o.endDate ?? o.date) >= today)
      .sort((a, b) => (a.date ?? "").localeCompare(b.date ?? ""))[0] ?? null
  );
}

const BLOCK = "flex flex-col gap-4 rounded-lg bg-teal-500 p-5 text-white sm:p-6";

/**
 * Teal next-moment card of the seller Home: the planner's real next moment
 * (same calendar the planner shows), the days left, a product photo from the
 * library as a suggestion and one "Make it" button into the Studio. Falls
 * back to the planner entry card when there is no upcoming moment.
 */
export async function NextMomentCard({ className }: { className?: string }) {
  const [t, root, { today }] = await Promise.all([
    getTranslations("seller.home.moment"),
    getTranslations(),
    plannerToday(),
  ]);
  const [calendar, skus] = await Promise.all([
    getPlannerCalendar(monthOf(today), 3),
    loadHomeSkus(),
  ]);
  const moment = calendar.ok ? nextMoment(calendar.data.occurrences, today) : null;
  if (!moment?.date) return <PlannerEntryCard className={className} />;

  const name = occurrenceName(root, moment);
  const days = Math.max(0, daysBetween(today, moment.date));
  const product = skus.ok ? (skus.data.find((sku) => !!sku.coverThumb) ?? null) : null;

  return (
    <section aria-labelledby="next-moment-title" className={cn(BLOCK, "justify-between", className)}>
      <div className="flex items-start gap-4">
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <p className="inline-flex items-center gap-1.5 text-caption font-semibold uppercase tracking-wide text-white/85">
            <CalendarDays aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
            {t("eyebrow")}
          </p>
          <h2 id="next-moment-title" className="truncate font-display text-title2">
            {name}
          </h2>
          <p className="mt-1 flex items-baseline gap-2">
            {days === 0 ? (
              <span className="font-display text-title1 font-extrabold">{t("today")}</span>
            ) : (
              <>
                <span className="font-display text-large-title font-extrabold leading-none metric">
                  {days}
                </span>
                <span className="text-body font-semibold text-white/90">
                  {t("daysLeft", { count: days })}
                </span>
              </>
            )}
          </p>
        </div>
        {product?.coverThumb ? (
          <figure className="flex w-20 shrink-0 flex-col gap-1 sm:w-24">
            {/* Read links are short-lived signed URLs; next/image would cache them. */}
            <img
              src={product.coverThumb}
              alt={t("productAlt", { name: product.name })}
              loading="lazy"
              decoding="async"
              referrerPolicy="no-referrer"
              className="aspect-[4/5] w-full rounded-md bg-teal-700 object-cover text-transparent"
            />
            <figcaption className="truncate text-caption text-white/90">{product.name}</figcaption>
          </figure>
        ) : null}
      </div>
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <Link
          href={product ? studioProductHref(product.id) : STUDIO_HREF}
          className="inline-flex h-12 flex-1 items-center justify-center gap-2 rounded-md bg-white px-5 text-subtitle font-semibold text-teal-700 outline-hidden transition-colors duration-150 ease-jr hover:bg-white/90 active:bg-white/80 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white motion-reduce:transition-none sm:flex-none"
        >
          {t("make")}
          <ArrowRight aria-hidden strokeWidth={ICON_STROKE} className="size-5" />
        </Link>
        <Link
          href={PLANNER_HREF}
          className="inline-flex min-h-11 items-center rounded-md text-body font-semibold text-white underline-offset-4 outline-hidden hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
        >
          {t("allMoments")}
        </Link>
      </div>
    </section>
  );
}

export function NextMomentCardSkeleton({ className }: { className?: string }) {
  const t = useTranslations("seller.home.moment");
  return (
    <div role="status" aria-busy className={cn(BLOCK, className)}>
      <p className="text-caption font-semibold uppercase tracking-wide text-white/85">{t("eyebrow")}</p>
      <div aria-hidden className="h-6 w-2/3 shimmer rounded-md bg-white/20" />
      <div aria-hidden className="h-10 w-1/3 shimmer rounded-md bg-white/20" />
      <div aria-hidden className="mt-auto h-12 w-32 rounded-md bg-white/20" />
      <span className="sr-only">{t("loading")}</span>
    </div>
  );
}
