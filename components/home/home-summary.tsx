import type { ReactNode } from "react";
import { Suspense } from "react";

import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ChevronRight } from "lucide-react";

import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { HEALTH_HREF } from "@/lib/nav/health-menu";
import { cn } from "@/lib/utils";

import { CountUpValue } from "./count-up-value";
import { brandScoreOf, loadHomeHealthCard } from "./home-data";

function Tile({
  label,
  children,
  hint,
  className,
}: {
  label: string;
  children: ReactNode;
  hint?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex min-w-0 flex-col gap-0.5 rounded-md bg-neutral-bg3 px-3 py-2.5", className)}>
      <dt className="truncate text-caption text-neutral-fg2">{label}</dt>
      <dd className="font-display text-title2 font-extrabold text-neutral-fg1 metric">{children}</dd>
      {hint ? <dd className="text-caption text-neutral-fg3 max-lg:hidden">{hint}</dd> : null}
    </div>
  );
}

async function BrandScoreTile() {
  const t = await getTranslations("seller.home.summary");
  const card = await loadHomeHealthCard();
  if (!card.ok) {
    return (
      <Tile label={t("brandScore")} hint={t("scoreError")}>
        -
      </Tile>
    );
  }
  const score = brandScoreOf(card.data);
  const { passed, total } = card.data.finalCompliance;
  return (
    <Tile
      label={t("brandScore")}
      hint={score === null ? t("noScore") : t("scoreHint", { passed, total })}
    >
      {score === null ? "-" : <CountUpValue value={score} />}
    </Tile>
  );
}

function BrandScoreTileSkeleton() {
  const t = useTranslations("seller.home.summary");
  return (
    <div role="status" aria-busy className="flex min-w-0 flex-col gap-1.5 rounded-md bg-neutral-bg3 px-3 py-2.5">
      <dt className="truncate text-caption text-neutral-fg2">{t("brandScore")}</dt>
      <dd className="h-8">
        <span aria-hidden className="block h-8 w-14 skeleton-shimmer rounded-md" />
        <span className="sr-only">{t("loading")}</span>
      </dd>
    </div>
  );
}

/**
 * "This month" summary on the seller Home: the brand score (streamed from the
 * health card data), promos made and credits used this month, with a link to
 * the full brand health page.
 */
export function HomeSummary({
  promosThisMonth,
  creditsUsed,
}: {
  promosThisMonth: number;
  creditsUsed: number;
}) {
  const t = useTranslations("seller.home.summary");
  return (
    <section
      aria-labelledby="home-summary-title"
      className="flex min-w-0 flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4 sm:p-5"
    >
      <div className="flex items-center justify-between gap-2">
        <h2 id="home-summary-title" className="text-title3 text-neutral-fg1">
          {t("title")}
        </h2>
        <Link
          href={HEALTH_HREF}
          className="inline-flex min-h-11 items-center gap-1 rounded-md px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
        >
          {t("viewDetail")}
          <ChevronRight aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
        </Link>
      </div>
      <dl className="grid grid-cols-3 gap-2 lg:grid-cols-1 lg:gap-3">
        <Suspense fallback={<BrandScoreTileSkeleton />}>
          <BrandScoreTile />
        </Suspense>
        <Tile label={t("promos")} hint={t("promosHint")}>
          <CountUpValue value={promosThisMonth} />
        </Tile>
        <Tile label={t("creditsUsed")} hint={t("creditsHint")}>
          <CountUpValue value={creditsUsed} />
        </Tile>
      </dl>
    </section>
  );
}
