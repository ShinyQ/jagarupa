"use client";

import { useState, useTransition } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";

import { ChevronRight, RotateCw } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { ActionResult } from "@/lib/actions/action-result";
import { getSellerHealthCard } from "@/lib/actions/health/get-seller-card";
import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import { formatCount, formatIdr } from "@/lib/health/format";
import { HEALTH_HREF } from "@/lib/nav/health-menu";
import type {
  SellerCardPeriod,
  SellerHealthCard as CardData,
} from "@/lib/types/health";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";


const PERIODS: readonly SellerCardPeriod[] = ["month", "30d"];

/**
 * Seller home health card (FR-036 to FR-038): credits, assets made, final
 * compliance in plain words and the money saved estimate. Loads on its own
 * (the home never waits), hides failed values behind a retry, and links to
 * the dashboard with "Lihat detail". No eval tile here (US4 scenario 4).
 */
export function SellerHealthCard({
  initial,
}: {
  initial: ActionResult<CardData>;
}) {
  const t = useTranslations("healthCard");
  const [period, setPeriod] = useState<SellerCardPeriod>(
    initial.ok ? initial.data.period : "month",
  );
  const [result, setResult] = useState(initial);
  const [pending, startTransition] = useTransition();

  function load(next: SellerCardPeriod) {
    setPeriod(next);
    startTransition(async () => {
      setResult(await getSellerHealthCard(next));
    });
  }

  return (
    <section
      aria-labelledby="health-card-title"
      aria-busy={pending || undefined}
      className="flex h-full min-w-0 flex-col gap-4 rounded-lg border border-neutral-stroke2 bg-card p-4 sm:p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2
          id="health-card-title"
          className="text-title3 text-neutral-fg1"
        >
          {t("title")}
        </h2>
        <div
          role="group"
          aria-label={t("periodLabel")}
          className="flex rounded-full bg-neutral-bg3"
        >
          {PERIODS.map((value) => (
            <button
              key={value}
              type="button"
              aria-pressed={period === value}
              disabled={pending}
              onClick={() => load(value)}
              className={cn(
                "min-h-11 min-w-11 rounded-full px-4 text-caption font-semibold outline-hidden focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none",
                period === value
                  ? "bg-brand-subtle text-brand-subtle-foreground"
                  : "text-neutral-fg2 hover:text-neutral-fg1",
              )}
            >
              {t(`period.${value}`)}
            </button>
          ))}
        </div>
      </div>

      {result.ok ? (
        <CardBody data={result.data} dim={pending} />
      ) : (
        <div role="alert" className="flex flex-col items-start gap-2">
          <p className="text-body text-neutral-fg2">{t("error")}</p>
          <Button
            type="button"
            variant="outline"
            className="min-h-11"
            disabled={pending}
            onClick={() => load(period)}
          >
            <RotateCw aria-hidden className={cn(pending && "animate-spin")} />
            {t("retry")}
          </Button>
        </div>
      )}

      <Link
        href={HEALTH_HREF}
        className="mt-auto inline-flex min-h-11 items-center gap-1 self-start rounded-md text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
      >
        {t("viewDetail")}
        <ChevronRight aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
      </Link>
    </section>
  );
}

function CardBody({ data, dim }: { data: CardData; dim: boolean }) {
  const { locale } = useHealthLabels();
  const t = useTranslations("healthCard");
  const th = useTranslations("health.value");

  return (
    <div className={cn("flex flex-col gap-3", dim && "opacity-60")}>
      <dl className="grid grid-cols-2 gap-3">
        <div className="min-w-0 rounded-md bg-neutral-bg3 px-3 py-2.5">
          <dt className="text-caption text-neutral-fg2">{t("credits")}</dt>
          <dd className="font-display text-title2 font-extrabold text-neutral-fg1 metric">
            {formatCount(data.creditsAvailable, locale)}
          </dd>
        </div>
        {data.empty ? null : (
          <div className="min-w-0 rounded-md bg-neutral-bg3 px-3 py-2.5">
            <dt className="text-caption text-neutral-fg2">{t("assetsMade")}</dt>
            <dd className="font-display text-title2 font-extrabold text-neutral-fg1 metric">
              {formatCount(data.assetsMade, locale)}
            </dd>
          </div>
        )}
      </dl>
      {data.empty ? (
        <p className="text-body text-neutral-fg2">{t("empty")}</p>
      ) : (
        <>
          <p className="text-body text-neutral-fg1">
            {t("compliance", {
              passed: data.finalCompliance.passed,
              total: data.finalCompliance.total,
            })}
          </p>
          {data.moneySavedIdr !== null ? (
            <div className="flex flex-col gap-1">
              <p className="flex flex-wrap items-center gap-2 text-body text-neutral-fg1">
                <span className="font-semibold">
                  {t("saved", { amount: formatIdr(data.moneySavedIdr) })}
                </span>
                <span className="rounded-full bg-neutral-bg3 px-2 py-0.5 text-caption font-semibold text-neutral-fg2">
                  {th("estimate")}
                </span>
              </p>
              <details>
                <summary className="inline-flex min-h-11 cursor-pointer list-none items-center rounded-md text-body text-brand-foreground outline-hidden focus-ring hover:underline [&::-webkit-details-marker]:hidden">
                  {th("methodToggle")}
                </summary>
                <p className="text-caption text-neutral-fg2">
                  {th("method", { version: data.modelVersion })}
                </p>
              </details>
            </div>
          ) : null}
        </>
      )}
    </div>
  );
}

/** Skeleton while the card streams in (FR-037). */
export function SellerHealthCardSkeleton() {
  const t = useTranslations("healthCard");
  return (
    <div
      role="status"
      aria-busy
      className="flex flex-col gap-4 rounded-lg border border-neutral-stroke2 bg-card p-4 sm:p-5"
    >
      <p className="text-title3 text-neutral-fg1">{t("title")}</p>
      <div className="grid grid-cols-2 gap-3">
        <div className="h-16 skeleton-shimmer rounded-md" />
        <div className="h-16 skeleton-shimmer rounded-md" />
      </div>
      <div className="h-5 w-3/4 skeleton-shimmer rounded-md" />
      <span className="sr-only">{t("loading")}</span>
    </div>
  );
}
