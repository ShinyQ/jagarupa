import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowLeft } from "lucide-react";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PlanDetail } from "@/components/planner/plan-detail";
import { PlanStateChip } from "@/components/planner/state-chip";
import { ErrorState } from "@/components/ui/error-state";
import { getPlan } from "@/lib/actions/planner/get-plan";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { PLANNER_HREF } from "@/lib/nav/seller-menu";
import { plannerCatalog, plannerToday } from "@/lib/planner/page-data";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export async function generateMetadata() {
  const t = await getTranslations("planner.detail");
  return { title: t("title") };
}

/** One plan (014 US3 to US6, T050): review a draft, or follow an active plan. */
export default async function PlanPage({ params }: { params: Promise<{ planId: string }> }) {
  const { planId } = await params;
  const t = await getTranslations("planner");
  const [plan, catalog, ctx, { timeZone, today }] = await Promise.all([
    getPlan(planId),
    plannerCatalog(),
    getTenantContext(),
    plannerToday(),
  ]);
  const permissions = ctx.ok ? ctx.data.permissions : [];

  const back = (
    <div className="pt-3">
      <Link
        href={PLANNER_HREF}
        className="-ml-2 inline-flex min-h-11 items-center gap-1 rounded-sm px-2 text-body text-brand-foreground outline-hidden focus-ring hover:underline"
      >
        <ArrowLeft aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
        {t("detail.back")}
      </Link>
    </div>
  );

  if (!plan.ok) {
    const missing = plan.error.code === "PLAN_NOT_FOUND" || plan.error.code === "NOT_FOUND";
    return (
      <PageContainer size="md">
        {back}
        <PageHeader title={t("detail.title")} className="pt-1 md:pt-1" />
        <ErrorState
          title={missing ? t("detail.notFound") : t("detail.loadError")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      </PageContainer>
    );
  }

  return (
    <PageContainer size="xl" className="pb-24 md:pb-6">
      {back}
      <PageHeader
        title={plan.data.name}
        className="pt-1 md:pt-1"
        meta={<PlanStateChip state={plan.data.state} />}
        description={plan.data.state === "draft" ? t("detail.draftHint") : undefined}
      />
      <PlanDetail
        plan={plan.data}
        products={catalog.productNames}
        thumbs={catalog.thumbs}
        customNames={catalog.customNames}
        channels={catalog.channels}
        presets={catalog.presets}
        canStart={permissions.includes("runs.start")}
        canCancel={permissions.includes("runs.cancel")}
        timeZone={timeZone}
        productOptions={catalog.products}
        engineCatalog={catalog.engineCatalog}
        today={today}
      />
    </PageContainer>
  );
}
