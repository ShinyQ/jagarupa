import { getTranslations } from "next-intl/server";

import { History } from "lucide-react";

import { buildVersionDetail, type VersionDetailSlots } from "@/components/brand/version-detail";
import { VersionList } from "@/components/brand/version-list";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { MessageBar } from "@/components/ui/message-bar";
import type { KitVersionSummary } from "@/lib/actions/brand/brand.types";
import { getKitVersion, listKitVersions } from "@/lib/actions/brand/versions.actions";

export async function generateMetadata() {
  const t = await getTranslations("brand.history");
  return { title: t("title") };
}

/** Newest versions that get a full card (logo, swatches, what changed). */
const DETAILED = 12;

async function versionDetails(
  versions: KitVersionSummary[],
): Promise<Record<number, VersionDetailSlots>> {
  const numbers = [...versions]
    .map((v) => v.version)
    .sort((a, b) => b - a)
    .slice(0, DETAILED + 1);
  const views = await Promise.all(numbers.map((n) => getKitVersion(n)));
  const out: Record<number, VersionDetailSlots> = {};
  await Promise.all(
    numbers.slice(0, DETAILED).map(async (n, i) => {
      const view = views[i];
      if (!view?.ok) return;
      const prev = views[i + 1];
      out[n] = await buildVersionDetail(view.data, prev?.ok ? prev.data : null);
    }),
  );
  return out;
}

/** Version history (T056, US5, spec 017 B8): newest first as visual cards, view and rollback. */
export default async function BrandHistoryPage() {
  const t = await getTranslations("brand");
  const versions = await listKitVersions();
  const details = versions.ok ? await versionDetails(versions.data) : {};

  return (
    <PageContainer className="pb-24 md:pb-6">
      <PageHeader
        back={{ href: "/app/brand", label: t("back") }}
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
        <VersionList versions={versions.data} details={details} />
      )}
    </PageContainer>
  );
}
