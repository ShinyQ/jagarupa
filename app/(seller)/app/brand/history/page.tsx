import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowLeft, History } from "lucide-react";

import { VersionList } from "@/components/brand/version-list";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { MessageBar } from "@/components/ui/message-bar";
import { listKitVersions } from "@/lib/actions/brand/versions.actions";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export async function generateMetadata() {
  const t = await getTranslations("brand.history");
  return { title: t("title") };
}

/** Version history (T056, US5): newest first, view and rollback. */
export default async function BrandHistoryPage() {
  const t = await getTranslations("brand");
  const versions = await listKitVersions();

  return (
    <PageContainer size="lg" className="pb-24 md:pb-6">
      <div className="pt-3">
        <Link
          href="/app/brand"
          className="-ml-2 inline-flex min-h-11 items-center gap-1.5 rounded-md px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover"
        >
          <ArrowLeft aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
          {t("back")}
        </Link>
      </div>
      <PageHeader
        className="pt-1 md:pt-1"
        title={t("history.title")}
        description={t("history.description")}
      />
      {!versions.ok ? (
        <MessageBar intent="error">{t("history.loadError")}</MessageBar>
      ) : versions.data.length === 0 ? (
        <EmptyState
          icon={History}
          title={t("history.empty")}
          description={t("page.emptyBody")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      ) : (
        <VersionList versions={versions.data} />
      )}
    </PageContainer>
  );
}
