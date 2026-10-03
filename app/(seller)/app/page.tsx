import { Suspense } from "react";

import { getLocale, getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowRight, ChevronRight, ImagePlus, Megaphone, Palette } from "lucide-react";

import { SellerHealthCardSkeleton } from "@/components/health/seller-health-card";
import { SellerHealthCardSection } from "@/components/health/seller-health-card-section";
import { PageContainer } from "@/components/layout/page-container";
import { PlannerEntryCard } from "@/components/planner/planner-entry-card";
import { runKindKey } from "@/components/runs/run-kind-label";
import { RunKindTile, RunList } from "@/components/runs/run-list";
import { RunStatusBadge } from "@/components/runs/run-status-badge";
import { SelfTestLauncher } from "@/components/runs/self-test-launcher";
import { CreditBalance } from "@/components/tenancy/credit-balance";
import { MessageBar } from "@/components/ui/message-bar";
import { getCredits } from "@/lib/actions/credits/credits.actions";
import { listRuns } from "@/lib/actions/runs/runs.actions";
import { isTerminalState } from "@/lib/actions/runs/runs.types";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { formatDateTime } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import { BRAND_HREF, LIBRARY_HREF, STUDIO_HREF } from "@/lib/nav/seller-menu";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export async function generateMetadata() {
  const t = await getTranslations("seller.home");
  return { title: t("title") };
}

const CHECKLIST = [
  { key: "photos", href: `${LIBRARY_HREF}/upload`, Icon: ImagePlus },
  { key: "brand", href: `${BRAND_HREF}/setup`, Icon: Palette },
  { key: "promo", href: STUDIO_HREF, Icon: Megaphone },
] as const;

/**
 * Seller home, Beranda (FR-003; 017 hub): a clay header block (greeting, shop
 * name, credits), the teal planner block, the run to continue, recent results
 * (or the first steps checklist for a new shop), the brand health card (013
 * FR-036, streamed in its own Suspense so the home never waits) and the
 * self-test launcher as a quiet secondary card.
 */
export default async function SellerHomePage() {
  const t = await getTranslations("seller.home");
  const tr = await getTranslations("runs");
  const rawLocale = await getLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;
  const [ctx, credits, runs] = await Promise.all([
    getTenantContext(),
    getCredits(),
    listRuns(5),
  ]);
  // The layout already redirected when the context failed.
  if (!ctx.ok) return null;

  const ongoing = runs.ok ? (runs.data.find((run) => !isTerminalState(run.state)) ?? null) : null;
  const newShop = runs.ok && runs.data.length === 0;

  return (
    <PageContainer size="xl">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12 lg:gap-6">
        <section
          aria-labelledby="home-greeting"
          className="flex flex-col gap-5 rounded-lg bg-clay-500 p-5 text-white sm:p-6 lg:col-span-8 lg:p-8"
        >
          <div className="flex flex-col gap-1">
            <p className="truncate text-subtitle font-semibold text-white/90">
              {ctx.data.tenant.displayName}
            </p>
            <h1 id="home-greeting" className="font-display text-title1">
              {t("greeting", { name: ctx.data.displayName })}
            </h1>
          </div>
          <CreditBalance result={credits} />
        </section>

        <PlannerEntryCard className="lg:col-span-4" />

        {ongoing ? (
          <section aria-labelledby="home-continue" className="flex flex-col gap-3 lg:col-span-12">
            <h2 id="home-continue" className="text-title3 text-neutral-fg1">
              {t("continueTitle")}
            </h2>
            <Link
              href={`/app/runs/${ongoing.runId}`}
              aria-label={tr("open", { kind: tr(`kind.${runKindKey(ongoing.kind)}`) })}
              className="group flex items-center gap-4 rounded-lg border border-neutral-stroke2 bg-card p-3 outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed motion-reduce:transition-none sm:p-4"
            >
              <RunKindTile kind={ongoing.kind} className="size-20" />
              <span className="flex min-w-0 flex-1 flex-col gap-1">
                <span className="truncate text-subtitle font-semibold text-neutral-fg1">
                  {tr(`kind.${runKindKey(ongoing.kind)}`)}
                </span>
                <span className="truncate text-caption text-neutral-fg3">
                  {tr("startedAt", { time: formatDateTime(ongoing.createdAt, locale) })}
                </span>
                <span className="flex">
                  <RunStatusBadge state={ongoing.state} />
                </span>
              </span>
              <span className="hidden items-center gap-1 text-body font-semibold text-brand-foreground sm:inline-flex">
                {t("continueAction")}
                <ArrowRight aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
              </span>
              <ChevronRight aria-hidden strokeWidth={ICON_STROKE} className="size-5 shrink-0 text-neutral-fg3 sm:hidden" />
            </Link>
          </section>
        ) : null}

        <section aria-labelledby="recent-runs" className="flex flex-col gap-3 lg:col-span-12">
          <div className="flex items-center justify-between gap-2">
            <h2 id="recent-runs" className="text-title3 text-neutral-fg1">
              {newShop ? t("checklistTitle") : t("recentRuns")}
            </h2>
            {newShop ? null : (
              <Link
                href="/app/runs"
                className="inline-flex min-h-11 items-center gap-1 rounded-md px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
              >
                {t("viewAll")}
                <ChevronRight aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
              </Link>
            )}
          </div>
          {!runs.ok ? (
            <MessageBar intent="error">{t("runsError")}</MessageBar>
          ) : newShop ? (
            <div className="flex flex-col gap-3">
              <p className="text-body text-neutral-fg2">{t("checklistBody")}</p>
              <ol className="grid grid-cols-1 gap-3 md:grid-cols-3">
                {CHECKLIST.map(({ key, href, Icon }, index) => (
                  <li key={key}>
                    <Link
                      href={href}
                      className="group flex h-full items-center gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4 outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed motion-reduce:transition-none md:flex-col md:items-start"
                    >
                      <span className="flex size-12 shrink-0 items-center justify-center rounded-lg bg-neutral-bg3 text-neutral-fg1">
                        <Icon aria-hidden strokeWidth={ICON_STROKE} className="size-6" />
                      </span>
                      <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                        <span className="text-caption font-semibold text-neutral-fg3 metric">
                          {t("checklistStep", { n: index + 1, total: CHECKLIST.length })}
                        </span>
                        <span className="text-subtitle font-semibold text-neutral-fg1">
                          {t(`checklist.${key}.title`)}
                        </span>
                        <span className="text-caption text-neutral-fg2">{t(`checklist.${key}.body`)}</span>
                      </span>
                      <ChevronRight
                        aria-hidden
                        strokeWidth={ICON_STROKE}
                        className="size-5 shrink-0 text-neutral-fg3 md:hidden"
                      />
                    </Link>
                  </li>
                ))}
              </ol>
            </div>
          ) : (
            <RunList runs={runs.data} layout="grid" />
          )}
        </section>

        <div className="lg:col-span-7">
          <Suspense fallback={<SellerHealthCardSkeleton />}>
            <SellerHealthCardSection />
          </Suspense>
        </div>
        <div className="lg:col-span-5">
          <SelfTestLauncher canStart={ctx.data.permissions.includes("runs.start")} />
        </div>
      </div>
    </PageContainer>
  );
}
