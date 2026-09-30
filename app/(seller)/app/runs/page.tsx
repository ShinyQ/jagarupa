import { getTranslations } from "next-intl/server";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { RunList } from "@/components/runs/run-list";
import { EmptyState } from "@/components/ui/empty-state";
import { MessageBar } from "@/components/ui/message-bar";
import { listRuns } from "@/lib/actions/runs/runs.actions";

export async function generateMetadata() {
  const t = await getTranslations("runs");
  return { title: t("title") };
}

export default async function RunsPage() {
  const t = await getTranslations("runs");
  const runs = await listRuns(50);

  return (
    <PageContainer size="md">
      <PageHeader title={t("title")} description={t("description")} />
      {!runs.ok ? (
        <MessageBar intent="error">{t("loadError")}</MessageBar>
      ) : runs.data.length === 0 ? (
        <EmptyState
          title={t("emptyTitle")}
          description={t("emptyBody")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      ) : (
        <RunList runs={runs.data} />
      )}
    </PageContainer>
  );
}
