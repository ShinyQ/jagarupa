import { getTranslations } from "next-intl/server";
import dynamic from "next/dynamic";
import Link from "next/link";

import { ArrowLeft } from "lucide-react";

import { CampaignRunView } from "@/components/campaign/run-view";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ErrorState } from "@/components/ui/error-state";
import { MessageBar } from "@/components/ui/message-bar";
import { getRunApproval } from "@/lib/actions/approval/approval.actions";
import { getCampaignRun } from "@/lib/actions/campaign/detail.actions";
import { getPlan } from "@/lib/actions/planner/get-plan";
import { getRun } from "@/lib/actions/runs/runs.actions";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { STUDIO_HREF } from "@/lib/nav/seller-menu";
import { CAMPAIGN_RUN_KINDS } from "@/lib/types/campaign";
import { PLAN_ID_PATTERN } from "@/lib/types/planner";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

// Only planner runs show the review nav; lazy keeps it out of the run page's
// first load (FR-032).
const ReviewNav = dynamic(() =>
  import("@/components/planner/review-nav").then((m) => m.ReviewNav),
);

export async function generateMetadata() {
  const t = await getTranslations("studio.run");
  return { title: t("title") };
}

/** Seller campaign run: live timeline, contact sheet, result and approval (006 T039, T061; 010 T036). */
export default async function StudioRunPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { id } = await params;
  // `?planId=` (014 T059): next and previous "Siap dicek" items of the plan.
  const rawPlanId = (await searchParams).planId;
  const planId = typeof rawPlanId === "string" && PLAN_ID_PATTERN.test(rawPlanId) ? rawPlanId : null;
  const t = await getTranslations("studio.run");
  const [ctx, run, detail, plan, approval] = await Promise.all([
    getTenantContext(),
    getRun(id),
    getCampaignRun(id),
    planId ? getPlan(planId) : Promise.resolve(null),
    getRunApproval(id),
  ]);

  const back = (
    <Link
      href={STUDIO_HREF}
      className="-ml-2 inline-flex min-h-11 items-center gap-1.5 rounded-md px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
    >
      <ArrowLeft aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
      {t("back")}
    </Link>
  );

  const isCampaign =
    run.ok && (CAMPAIGN_RUN_KINDS as readonly string[]).includes(run.data.kind);
  const permissions = ctx.ok ? ctx.data.permissions : [];
  const demo = ctx.ok ? ctx.data.demo : false;

  return (
    <PageContainer size="xl" className="pb-24 md:pb-6">
      <div className="pt-3">{back}</div>
      <PageHeader title={t("title")} className="pt-1 md:pt-1" />
      {plan && plan.ok ? (
        <ReviewNav className="mb-4" planId={plan.data.planId} items={plan.data.items} currentRunId={id} />
      ) : null}
      {!run.ok ? (
        <ErrorState
          title={run.error.code === "NOT_FOUND" ? t("notFound") : t("loadError")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      ) : !isCampaign ? (
        <MessageBar intent="info">
          {t("notCampaign")}{" "}
          <Link
            href={`/app/runs/${encodeURIComponent(run.data.runId)}`}
            className="rounded-md font-semibold text-brand-foreground underline-offset-2 outline-hidden focus-ring hover:underline"
          >
            {t("openGeneric")}
          </Link>
        </MessageBar>
      ) : (
        <CampaignRunView
          run={run.data}
          initialDetail={detail.ok ? detail.data : null}
          canCancel={permissions.includes("runs.cancel")}
          canPin={!demo && permissions.includes("runs.start")}
          demo={demo}
          initialApproval={approval.ok ? approval.data : null}
        />
      )}
    </PageContainer>
  );
}
