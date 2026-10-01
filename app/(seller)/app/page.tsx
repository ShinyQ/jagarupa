import { Suspense } from "react";

import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { SellerHealthCardSkeleton } from "@/components/health/seller-health-card";
import { SellerHealthCardSection } from "@/components/health/seller-health-card-section";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PlannerEntryCard } from "@/components/planner/planner-entry-card";
import { RunList } from "@/components/runs/run-list";
import { SelfTestLauncher } from "@/components/runs/self-test-launcher";
import { CreditBalance } from "@/components/tenancy/credit-balance";
import { EmptyState } from "@/components/ui/empty-state";
import { MessageBar } from "@/components/ui/message-bar";
import { getCredits } from "@/lib/actions/credits/credits.actions";
import { listRuns } from "@/lib/actions/runs/runs.actions";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";

export async function generateMetadata() {
  const t = await getTranslations("seller.home");
  return { title: t("title") };
}

/**
 * Seller home (FR-003): shop name, credit balance, the brand health card
 * (013 FR-036, streamed in its own Suspense so the home never waits) and
 * recent runs.
 */
export default async function SellerHomePage() {
  const t = await getTranslations("seller.home");
  const [ctx, credits, runs] = await Promise.all([
    getTenantContext(),
    getCredits(),
    listRuns(5),
  ]);
  // The layout already redirected when the context failed.
  if (!ctx.ok) return null;

  return (
    <PageContainer size="md">
      <PageHeader
        title={ctx.data.tenant.displayName}
        description={t("greeting", { name: ctx.data.displayName })}
      />
      <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
        <CreditBalance result={credits} />
        <SelfTestLauncher
          canStart={ctx.data.permissions.includes("runs.start")}
        />
      </div>

      <PlannerEntryCard className="mt-4" />
      <div className="mt-4">
        <Suspense fallback={<SellerHealthCardSkeleton />}>
          <SellerHealthCardSection />
        </Suspense>
      </div>

      <section aria-labelledby="recent-runs" className="mt-6">
        <div className="mb-2 flex items-center justify-between gap-2">
          <h2
            id="recent-runs"
            className="text-subtitle font-semibold text-neutral-fg1"
          >
            {t("recentRuns")}
          </h2>
          <Link
            href="/app/runs"
            className="inline-flex min-h-11 items-center rounded-sm px-2 text-body text-brand-foreground outline-hidden focus-ring hover:underline"
          >
            {t("viewAll")}
          </Link>
        </div>
        {!runs.ok ? (
          <MessageBar intent="error">{t("runsError")}</MessageBar>
        ) : runs.data.length === 0 ? (
          <EmptyState
            size="sm"
            title={t("emptyRunsTitle")}
            description={t("emptyRunsBody")}
            className="rounded-lg border border-neutral-stroke2 bg-card"
          />
        ) : (
          <RunList runs={runs.data} />
        )}
      </section>
    </PageContainer>
  );
}
