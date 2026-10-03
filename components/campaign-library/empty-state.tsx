import Link from "next/link";

import { GalleryVerticalEnd, ImageIcon } from "lucide-react";
import { useTranslations } from "next-intl";

import { buttonVariants } from "@/components/ui/button";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { RUNS_HREF, STUDIO_HREF, studioRunHref } from "@/lib/nav/seller-menu";

export type LatestPromo = {
  runId: string;
  title: string | null;
  thumb: string | null;
};

/**
 * No approved campaign yet (US3 scenario 4): explains how campaigns get here,
 * shows the seller's latest promo result when there is one, and offers the
 * Studio.
 */
export function CampaignsEmptyState({
  canCreate,
  latest,
}: {
  canCreate: boolean;
  latest: LatestPromo | null;
}) {
  const t = useTranslations("campaignLibrary.empty");
  return (
    <section
      aria-labelledby="campaigns-empty"
      className="grid gap-6 rounded-lg border border-neutral-stroke2 bg-card p-5 md:grid-cols-[minmax(0,1fr)_minmax(0,18rem)] md:items-center md:gap-10 md:p-8"
    >
      <div className="flex flex-col items-start gap-3">
        <span
          aria-hidden
          className="flex size-12 items-center justify-center rounded-lg bg-brand-subtle text-brand-subtle-foreground"
        >
          <GalleryVerticalEnd strokeWidth={ICON_STROKE} className="size-6" />
        </span>
        <h2 id="campaigns-empty" className="text-title2 text-neutral-fg1">
          {t("title")}
        </h2>
        <p className="max-w-prose text-body text-neutral-fg2">{t("body")}</p>
        <ol className="flex flex-col gap-1.5 text-body text-neutral-fg2">
          {(["make", "approve", "reuse"] as const).map((step, index) => (
            <li key={step} className="flex items-start gap-2.5">
              <span
                aria-hidden
                className="mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full bg-neutral-bg3 text-caption font-semibold text-neutral-fg1 tabular-nums"
              >
                {index + 1}
              </span>
              {t(`steps.${step}`)}
            </li>
          ))}
        </ol>
        <div className="mt-2 flex w-full flex-col gap-2 sm:w-auto sm:flex-row">
          {canCreate ? (
            <Link
              href={STUDIO_HREF}
              className={buttonVariants({ variant: "primary", size: "lg" })}
            >
              {t("action")}
            </Link>
          ) : null}
          <Link
            href={latest ? studioRunHref(latest.runId) : RUNS_HREF}
            className={buttonVariants({ variant: "outline", size: "lg" })}
          >
            {latest ? t("openLatest") : t("openHistory")}
          </Link>
        </div>
      </div>

      {latest ? (
        <Link
          href={studioRunHref(latest.runId)}
          className="group flex flex-col gap-2 rounded-lg outline-hidden focus-ring"
        >
          <span className="relative block aspect-[4/5] overflow-hidden rounded-lg bg-neutral-bg3">
            {latest.thumb ? (
              /* Short-lived read link; next/image would cache it. */
              <img
                src={latest.thumb}
                alt={t("latestAlt", { name: latest.title ?? t("latestTitle") })}
                loading="lazy"
                decoding="async"
                referrerPolicy="no-referrer"
                className="size-full object-cover transition-opacity duration-150 ease-jr group-hover:opacity-90 motion-reduce:transition-none"
              />
            ) : (
              <span className="flex size-full items-center justify-center text-neutral-fg3">
                <ImageIcon
                  aria-hidden
                  strokeWidth={ICON_STROKE}
                  className="size-8"
                />
              </span>
            )}
            <span className="absolute top-2 left-2 rounded-full bg-card px-2.5 py-1 text-caption font-semibold text-neutral-fg1">
              {t("latestBadge")}
            </span>
          </span>
          <span className="flex flex-col gap-0.5 px-0.5">
            <span className="truncate text-body font-semibold text-neutral-fg1 group-hover:underline">
              {latest.title ?? t("latestTitle")}
            </span>
            <span className="text-caption text-neutral-fg3">
              {t("latestHint")}
            </span>
          </span>
        </Link>
      ) : null}
    </section>
  );
}
