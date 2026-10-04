import { getLocale, getTranslations } from "next-intl/server";
import Link from "next/link";

import { ChevronRight, ClipboardList, ImageIcon } from "lucide-react";

import { buttonVariants } from "@/components/ui/button";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { type AppLocale, DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import {
  addMonths,
  daysBetween,
  formatMonth,
  formatPlanDate,
  monthOf,
  occurrenceName,
} from "@/lib/planner/format";
import { PLANNER_NEW_HREF, plannerPlanHref } from "@/lib/planner/routes";
import type { Occurrence, Plan } from "@/lib/types/planner";
import { cn } from "@/lib/utils";

import { PlanStateChip } from "./state-chip";

export type RailProduct = { id: string; name: string; thumb: string | null };

const OPEN_STATES: ReadonlySet<Plan["state"]> = new Set(["draft", "active"]);

async function railText() {
  const root = await getTranslations();
  const t = await getTranslations("planner");
  const raw = await getLocale();
  const locale: AppLocale = isLocale(raw) ? raw : DEFAULT_LOCALE;
  return { root, t, locale };
}

/**
 * "Coming up" rail card (server rendered, no client JS): the next plannable
 * moments, each with a suggested product photo from the Library and a "Make
 * it" link that opens the plan wizard with that moment and product picked.
 */
export async function ComingUp({
  moments,
  products,
  today,
}: {
  moments: Occurrence[];
  products: RailProduct[];
  today: string;
}) {
  if (moments.length === 0) return null;
  const { root, t, locale } = await railText();
  return (
    <section
      aria-labelledby="planner-coming-up"
      className="flex flex-col rounded-lg border border-neutral-stroke2 bg-card"
    >
      <div className="flex flex-col gap-0.5 px-4 pt-4 pb-2">
        <h2 id="planner-coming-up" className="text-subtitle font-semibold text-neutral-fg1">
          {t("rail.comingUp")}
        </h2>
        <p className="text-caption text-neutral-fg3">{t("rail.comingUpHint")}</p>
      </div>
      <ul className="flex flex-col">
        {moments.map((occurrence, index) => {
          const date = occurrence.date as string;
          const name = occurrenceName(root, occurrence);
          const product = products.length > 0 ? products[index % products.length] : null;
          const days = Math.max(0, daysBetween(today, date));
          const query = new URLSearchParams({ occ: occurrence.occurrenceId, from: monthOf(date) });
          if (product) query.set("sku", product.id);
          return (
            <li
              key={occurrence.occurrenceId}
              className="flex items-center gap-3 border-t border-neutral-stroke2 px-4 py-3"
            >
              <span className="relative block size-14 shrink-0 overflow-hidden rounded-md bg-neutral-bg3">
                {product?.thumb ? (
                  // Short-lived read link; next/image would cache it.
                  <img
                    src={product.thumb}
                    alt={t("rail.suggested", { name: product.name })}
                    loading="lazy"
                    decoding="async"
                    referrerPolicy="no-referrer"
                    className="size-full object-cover"
                  />
                ) : (
                  <span className="flex size-full items-center justify-center text-neutral-fg3">
                    <ImageIcon aria-hidden strokeWidth={ICON_STROKE} className="size-5" />
                  </span>
                )}
              </span>
              <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                <span className="truncate text-body font-semibold text-neutral-fg1">{name}</span>
                <span className="flex flex-wrap items-center gap-x-1.5 text-caption text-neutral-fg3">
                  <span>{formatPlanDate(date, locale, "short")}</span>
                  <span aria-hidden>{"\u00b7"}</span>
                  <span
                    className={cn(
                      "font-semibold",
                      days <= 7 ? "text-brand-foreground" : "text-tone-teal-fg",
                    )}
                  >
                    {t("rail.inDays", { count: days })}
                  </span>
                </span>
              </span>
              <Link
                href={`${PLANNER_NEW_HREF}?${query.toString()}`}
                aria-label={t("rail.makeFor", { name })}
                className={buttonVariants({ variant: "secondary", className: "shrink-0 px-3" })}
              >
                {t("rail.make")}
              </Link>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function planPeriod(plan: Plan, locale: AppLocale, until: string): string {
  const end = addMonths(plan.period.startMonth, Math.max(0, plan.period.months - 1));
  return plan.period.months > 1
    ? `${formatMonth(plan.period.startMonth, locale)} ${until} ${formatMonth(end, locale)}`
    : formatMonth(plan.period.startMonth, locale);
}

function PlanRow({ plan, locale, t }: { plan: Plan; locale: AppLocale; t: Awaited<ReturnType<typeof railText>>["t"] }) {
  const items = plan.items.filter((item) => item.state !== "cancelled").length;
  const totals = plan.state === "draft" ? null : plan.totals;
  const share = totals && items > 0 ? Math.min(100, Math.round((totals.done / items) * 100)) : 0;
  return (
    <li className="border-t border-neutral-stroke2">
      <Link
        href={plannerPlanHref(plan.planId)}
        className="flex min-h-16 items-center gap-3 px-4 py-3 outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed motion-reduce:transition-none"
      >
        <span className="flex min-w-0 flex-1 flex-col gap-1.5">
          <span className="flex min-w-0 items-center gap-2">
            <span className="truncate text-body font-semibold text-neutral-fg1">{plan.name}</span>
          </span>
          <span className="flex flex-wrap items-center gap-2 text-caption text-neutral-fg3">
            <PlanStateChip state={plan.state} />
            <span>{planPeriod(plan, locale, t("common.until"))}</span>
            <span aria-hidden>{"\u00b7"}</span>
            <span>{totals ? t("plans.progress", { done: totals.done, total: items }) : t("plans.items", { count: items })}</span>
          </span>
          {totals ? (
            <span aria-hidden className="block h-1.5 overflow-hidden rounded-full bg-neutral-bg3">
              <span className="block h-full rounded-full bg-teal-500" style={{ width: `${share}%` }} />
            </span>
          ) : null}
        </span>
        <ChevronRight aria-hidden strokeWidth={ICON_STROKE} className="size-5 shrink-0 text-neutral-fg3" />
      </Link>
    </li>
  );
}

/**
 * Plans rail card: open plans (draft, running) first; finished and cancelled
 * plans fold under a native disclosure so the rail stays short.
 */
export async function PlansRail({ plans, loadError }: { plans: Plan[]; loadError: boolean }) {
  const { t, locale } = await railText();
  const open = plans.filter((plan) => OPEN_STATES.has(plan.state));
  const past = plans.filter((plan) => !OPEN_STATES.has(plan.state));
  return (
    <section
      aria-labelledby="my-plans"
      className="flex flex-col overflow-hidden rounded-lg border border-neutral-stroke2 bg-card"
    >
      <div className="flex items-baseline justify-between gap-2 px-4 pt-4 pb-2">
        <h2 id="my-plans" className="text-subtitle font-semibold text-neutral-fg1">
          {t("rail.openPlans")}
        </h2>
        {open.length > 0 ? (
          <span className="font-display text-caption font-bold text-neutral-fg3 metric">{open.length}</span>
        ) : null}
      </div>
      {loadError ? (
        <p className="border-t border-neutral-stroke2 px-4 py-3 text-caption text-status-danger-fg">{t("plans.loadError")}</p>
      ) : open.length === 0 ? (
        <div className="flex items-start gap-3 border-t border-neutral-stroke2 px-4 py-3">
          <ClipboardList aria-hidden strokeWidth={ICON_STROKE} className="mt-0.5 size-5 shrink-0 text-neutral-fg3" />
          <p className="flex flex-col gap-0.5">
            <span className="text-body font-semibold text-neutral-fg1">{t("plans.empty")}</span>
            <span className="text-caption text-neutral-fg3">{t("plans.emptyBody")}</span>
          </p>
        </div>
      ) : (
        <ul className="flex flex-col">
          {open.map((plan) => (
            <PlanRow key={plan.planId} plan={plan} locale={locale} t={t} />
          ))}
        </ul>
      )}
      {past.length > 0 ? (
        <details className="group border-t border-neutral-stroke2">
          <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-2 px-4 text-body font-semibold text-neutral-fg2 outline-hidden focus-ring hover:bg-subtle-hover [&::-webkit-details-marker]:hidden">
            {t("rail.pastPlans", { count: past.length })}
            <ChevronRight
              aria-hidden
              strokeWidth={ICON_STROKE}
              className="size-4 transition-transform duration-150 ease-jr group-open:rotate-90 motion-reduce:transition-none"
            />
          </summary>
          <ul className="flex flex-col">
            {past.map((plan) => (
              <PlanRow key={plan.planId} plan={plan} locale={locale} t={t} />
            ))}
          </ul>
        </details>
      ) : null}
    </section>
  );
}
