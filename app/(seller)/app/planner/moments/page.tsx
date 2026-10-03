import { getTranslations } from "next-intl/server";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { CustomMomentsManager } from "@/components/planner/custom-moments-manager";
import { ErrorState } from "@/components/ui/error-state";
import { NoticeChip } from "@/components/ui/notice-chip";
import { listCustomMoments } from "@/lib/actions/planner/list-custom-moments";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { PLANNER_HREF } from "@/lib/nav/seller-menu";
import { plannerToday } from "@/lib/planner/page-data";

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
    <PageContainer className="pb-24 md:pb-6">
      <PageHeader
        className="pt-3 md:pt-4"
        back={{ href: PLANNER_HREF, label: t("title") }}
        title={t("custom.title")}
        description={t("custom.description")}
        meta={demo ? <NoticeChip>{t("custom.demoNote")}</NoticeChip> : undefined}
      />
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
