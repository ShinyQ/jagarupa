import { getTranslations } from "next-intl/server";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PlanDetail } from "@/components/planner/plan-detail";
import { PlanStateChip } from "@/components/planner/state-chip";
import { ErrorState } from "@/components/ui/error-state";
import { getPlan } from "@/lib/actions/planner/get-plan";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { PLANNER_HREF } from "@/lib/nav/seller-menu";
import { plannerCatalog, plannerToday } from "@/lib/planner/page-data";
import type { Plan } from "@/lib/types/planner";

/** Header meter: items done out of the plan's live items (drafts show only their item count). */
async function PlanMeter({ plan }: { plan: Plan }) {
  const t = await getTranslations("planner");
  const total = plan.items.filter((item) => item.state !== "cancelled").length;
  if (plan.state === "draft" || total === 0) {
    return <span className="text-caption font-semibold text-neutral-fg2">{t("plans.items", { count: total })}</span>;
  }
  const done = Math.min(plan.totals?.done ?? 0, total);
  const label = t("plans.progress", { done, total });
  return (
    <span className="inline-flex items-center gap-2.5">
      <span
        role="meter"
        aria-label={t("progress.title")}
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={done}
        aria-valuetext={label}
        className="block h-2 w-32 overflow-hidden rounded-full bg-neutral-bg4 sm:w-48"
      >
        <span
          className="block h-full rounded-full bg-teal-500 transition-[width] duration-300 ease-jr motion-reduce:transition-none"
          style={{ width: `${Math.round((done / total) * 100)}%` }}
        />
      </span>
      <span className="text-caption font-semibold text-neutral-fg2 metric">{label}</span>
    </span>
  );
}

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

  const back = { href: PLANNER_HREF, label: t("detail.back") };

  if (!plan.ok) {
    const missing = plan.error.code === "PLAN_NOT_FOUND" || plan.error.code === "NOT_FOUND";
    return (
      <PageContainer>
        <PageHeader back={back} title={t("detail.title")} className="pt-3 md:pt-4" />
        <ErrorState
          title={missing ? t("detail.notFound") : t("detail.loadError")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      </PageContainer>
    );
  }

  return (
    <PageContainer className="pb-24 md:pb-6">
      <PageHeader
        back={back}
        title={plan.data.name}
        className="pt-3 md:pt-4"
        meta={
          <span className="flex flex-wrap items-center gap-x-4 gap-y-2">
            <PlanStateChip state={plan.data.state} />
            <PlanMeter plan={plan.data} />
          </span>
        }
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
