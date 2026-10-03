import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowLeft } from "lucide-react";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PlannerSettingsForm } from "@/components/planner/planner-settings-form";
import { ErrorState } from "@/components/ui/error-state";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { PLANNER_HREF } from "@/lib/nav/seller-menu";
import { plannerToday } from "@/lib/planner/page-data";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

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
      <PageHeader title={t("settings.title")} description={t("settings.description")} className="pt-1 md:pt-1" />
      {settings.ok ? (
        <PlannerSettingsForm initial={settings.data} canEdit={!demo} />
      ) : (
        <ErrorState title={t("settings.loadError")} className="rounded-lg border border-neutral-stroke2 bg-card" />
      )}
    </PageContainer>
  );
}
