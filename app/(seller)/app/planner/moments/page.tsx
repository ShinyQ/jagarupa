import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowLeft } from "lucide-react";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { CustomMomentsManager } from "@/components/planner/custom-moments-manager";
import { ErrorState } from "@/components/ui/error-state";
import { listCustomMoments } from "@/lib/actions/planner/list-custom-moments";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { PLANNER_HREF } from "@/lib/nav/seller-menu";
import { plannerToday } from "@/lib/planner/page-data";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export async function generateMetadata() {
  const t = await getTranslations("planner.custom");
  return { title: t("title") };
}

/** Custom moments (014 US7, T068), at most 10. */
export default async function CustomMomentsPage() {
  const t = await getTranslations("planner");
  const [moments, ctx, { today }] = await Promise.all([listCustomMoments(), getTenantContext(), plannerToday()]);
  const demo = ctx.ok ? ctx.data.demo : true;
  return (
    <PageContainer size="sm" className="pb-24 md:pb-6">
      <div className="pt-3">
        <Link
          href={PLANNER_HREF}
          className="-ml-2 inline-flex min-h-11 items-center gap-1 rounded-sm px-2 text-body text-brand-foreground outline-hidden focus-ring hover:underline"
        >
          <ArrowLeft aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
          {t("title")}
        </Link>
      </div>
      <PageHeader title={t("custom.title")} description={t("custom.description")} className="pt-1 md:pt-1" />
      {moments.ok ? (
        <CustomMomentsManager
          initial={[...moments.data].sort((a, b) => a.date.localeCompare(b.date))}
          today={today}
          canEdit={!demo}
        />
      ) : (
        <ErrorState title={t("custom.loadError")} className="rounded-lg border border-neutral-stroke2 bg-card" />
      )}
    </PageContainer>
  );
}
