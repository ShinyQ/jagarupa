import { Suspense } from "react";

import { getTranslations } from "next-intl/server";

import { ContinueCard } from "@/components/home/continue-card";
import { HomeChecklist } from "@/components/home/home-checklist";
import { coverByName, isPromoRun, jakartaMonth, loadHomeSkus } from "@/components/home/home-data";
import { HomeHeader, type StripTile } from "@/components/home/home-header";
import { HomeSummary } from "@/components/home/home-summary";
import { NextMomentCard, NextMomentCardSkeleton } from "@/components/home/next-moment-card";
import { RecentPromos } from "@/components/home/recent-promos";
import { SystemCheck } from "@/components/home/system-check";
import { PageContainer } from "@/components/layout/page-container";
import { PageGrid, PageGridAside, PageGridMain } from "@/components/layout/page-grid";
import { MessageBar } from "@/components/ui/message-bar";
import { getBrand } from "@/lib/actions/brand/brand.actions";
import { getCredits } from "@/lib/actions/credits/credits.actions";
import { getLibraryLimits } from "@/lib/actions/library/limits.actions";
import { listRuns } from "@/lib/actions/runs/runs.actions";
import { isTerminalState } from "@/lib/actions/runs/runs.types";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { LIBRARY_HREF } from "@/lib/nav/seller-menu";

export async function generateMetadata() {
  const t = await getTranslations("seller.home");
  return { title: t("title") };
}

/** Recent runs read for the hub: enough for 6 promos, the month counts and the checklist. */
const RUN_WINDOW = 30;
const RECENT_PROMOS = 6;
const STRIP_SIZE = 3;

/**
 * Seller home, Beranda (FR-003; 017 hub): the clay header (shop, greeting,
 * credits, brand score chip, last promo images), the teal next-moment card,
 * the run to continue, the new-seller checklist while a step is open, recent
 * promos as photo cards and the "This month" summary. Slow parts (brand score,
 * next moment) stream in their own Suspense so the home never waits. The
 * self-test sits in a quiet "Check the system" disclosure for owners.
 */
export default async function SellerHomePage() {
  const t = await getTranslations("seller.home");
  const [ctx, credits, runs, brand, limits, skus] = await Promise.all([
    getTenantContext(),
    getCredits(),
    listRuns(RUN_WINDOW),
    getBrand(),
    getLibraryLimits(),
    loadHomeSkus(),
  ]);
  // The layout already redirected when the context failed.
  if (!ctx.ok) return null;

  const all = runs.ok ? runs.data : [];
  const promos = all.filter(isPromoRun);
  const ongoing = all.find((run) => run.kind !== "self_test" && !isTerminalState(run.state)) ?? null;
  const covers = coverByName(skus);

  const promoTiles: StripTile[] = promos
    .filter((run) => !!run.heroThumbUrl)
    .slice(0, STRIP_SIZE)
    .map((run) => ({
      key: run.runId,
      href: `/app/runs/${run.runId}`,
      src: run.heroThumbUrl as string,
      alt: run.title ?? t("strip.promoAlt"),
    }));
  const productTiles: StripTile[] = skus.ok
    ? skus.data
        .filter((sku) => !!sku.coverThumb && !promoTiles.some((tile) => tile.alt === sku.name))
        .slice(0, STRIP_SIZE - promoTiles.length)
        .map((sku) => ({
          key: sku.id,
          href: `${LIBRARY_HREF}/products/${encodeURIComponent(sku.id)}`,
          src: sku.coverThumb as string,
          alt: sku.name,
        }))
    : [];
  // Promo images first; product photos fill the strip while there are fewer than 3.
  const strip = [...promoTiles, ...productTiles];
  const stripKind =
    productTiles.length === 0 ? "promos" : promoTiles.length === 0 ? "products" : "mixed";

  // Unknown states (a failed read) count as done so the checklist never nags by mistake.
  const done = {
    photos:
      !limits.ok && !skus.ok
        ? true
        : (limits.ok && limits.data.activeAssets > 0) || (skus.ok && skus.data.length > 0),
    brand: brand.ok ? brand.data.status === "active" : true,
    promo: runs.ok ? promos.length > 0 : true,
  };
  const showChecklist = !(done.photos && done.brand && done.promo);

  const month = jakartaMonth(new Date());
  const thisMonth = all.filter((run) => jakartaMonth(run.createdAt) === month);
  const promosThisMonth = thisMonth.filter((run) => isPromoRun(run) && run.state === "succeeded").length;
  const creditsUsed = thisMonth.reduce((sum, run) => sum + (run.credits?.actual ?? 0), 0);
  const firstName = ctx.data.displayName.trim().split(/\s+/)[0] || ctx.data.displayName;

  return (
    <PageContainer>
      <div className="flex flex-col gap-6">
        <div className="grid grid-cols-1 gap-4 stagger-in lg:grid-cols-12 lg:gap-6">
          <HomeHeader
            className="lg:col-span-8"
            shopName={ctx.data.tenant.displayName}
            firstName={firstName}
            credits={credits}
            strip={strip}
            stripKind={stripKind}
          />
          <Suspense fallback={<NextMomentCardSkeleton className="lg:col-span-4" />}>
            <NextMomentCard className="lg:col-span-4" />
          </Suspense>
        </div>

        <PageGrid variant="8-4" className="lg:gap-6">
          <PageGridMain>
            {ongoing ? <ContinueCard run={ongoing} /> : null}
            {showChecklist ? <HomeChecklist done={done} /> : null}
            {!runs.ok ? (
              <MessageBar intent="error">{t("runsError")}</MessageBar>
            ) : showChecklist && promos.length === 0 ? null : (
              <RecentPromos runs={promos.slice(0, RECENT_PROMOS)} covers={covers} />
            )}
          </PageGridMain>
          <PageGridAside>
            <HomeSummary promosThisMonth={promosThisMonth} creditsUsed={creditsUsed} />
          </PageGridAside>
        </PageGrid>

        {ctx.data.roles.includes("owner") ? (
          <SystemCheck canStart={ctx.data.permissions.includes("runs.start")} />
        ) : null}
      </div>
    </PageContainer>
  );
}
