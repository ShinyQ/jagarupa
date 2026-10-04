import { getTranslations } from "next-intl/server";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PlannerSettingsForm } from "@/components/planner/planner-settings-form";
import { ErrorState } from "@/components/ui/error-state";
import { NoticeChip } from "@/components/ui/notice-chip";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { PLANNER_HREF } from "@/lib/nav/seller-menu";
import { plannerToday } from "@/lib/planner/page-data";

export async function generateMetadata() {
  const t = await getTranslations("planner.settings");
  return { title: t("title") };
}

/** Planner settings (014 US1, T034): time zone, province, reminders. */
export default async function PlannerSettingsPage() {
  const t = await getTranslations("planner");
  const [{ settings }, ctx] = await Promise.all([plannerToday(), getTenantContext()]);
  const demo = ctx.ok ? ctx.data.demo : true;
  return (
    <PageContainer className="pb-24 md:pb-6">
      <PageHeader
        className="pt-3 md:pt-4"
        back={{ href: PLANNER_HREF, label: t("title") }}
        title={t("settings.title")}
        description={t("settings.description")}
        meta={demo ? <NoticeChip>{t("settings.demoNote")}</NoticeChip> : undefined}
      />
      {settings.ok ? (
        <PlannerSettingsForm initial={settings.data} canEdit={!demo} />
      ) : (
        <ErrorState title={t("settings.loadError")} className="rounded-lg border border-neutral-stroke2 bg-card" />
      )}
    </PageContainer>
  );
}
