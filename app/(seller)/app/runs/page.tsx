import { getTranslations } from "next-intl/server";

import { History } from "lucide-react";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { MessageBar } from "@/components/ui/message-bar";
import { listRuns } from "@/lib/actions/runs/runs.actions";

import { RunHistory } from "./run-history";

export async function generateMetadata() {
  const t = await getTranslations("runs");
  return { title: t("title") };
}

/** Riwayat / History: every run of the shop with plain status chips (017). */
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
          icon={History}
          title={t("emptyTitle")}
          description={t("emptyBody")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      ) : (
        <RunHistory runs={runs.data} />
      )}
    </PageContainer>
  );
}
