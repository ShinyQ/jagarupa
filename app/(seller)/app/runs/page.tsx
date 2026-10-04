import { getTranslations } from "next-intl/server";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { MessageBar } from "@/components/ui/message-bar";
import { listRuns } from "@/lib/actions/runs/runs.actions";

import { RunHistory } from "./run-history";

export async function generateMetadata() {
  const t = await getTranslations("runs");
  return { title: t("title") };
}

/** Riwayat / History: promos with their photo and verdict; system work under "All activity" (017). */
export default async function RunsPage() {
  const t = await getTranslations("runs");
  const runs = await listRuns(50);

  return (
    <PageContainer>
      <PageHeader title={t("title")} description={t("description")} />
      {!runs.ok ? (
        <MessageBar intent="error">{t("loadError")}</MessageBar>
      ) : (
        <RunHistory runs={runs.data} />
      )}
    </PageContainer>
  );
}
