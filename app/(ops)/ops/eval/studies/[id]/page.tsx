import { getTranslations } from "next-intl/server";

import { InviteList } from "@/components/eval/invite-list";
import { StudyEditor, StudyResultsPanel } from "@/components/eval/study-editor";
import { PageContainer } from "@/components/layout/page-container";
import { OpsPageHeader } from "@/components/ops/ops-page-header";
import { Badge } from "@/components/ui/badge";
import { ErrorState } from "@/components/ui/error-state";
import { getStudy } from "@/lib/actions/ops-eval/studies";
import { localizeError } from "@/lib/i18n/error-message";
import { OPS_STUDIES_HREF } from "@/lib/nav/ops-menu";

export async function generateMetadata() {
  const t = await getTranslations("study.list");
  return { title: t("title"), robots: { index: false } };
}

/** One preference study: stimuli, invites and results (FR-051 to FR-055). */
export default async function StudyPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const t = await getTranslations("study");
  const te = await getTranslations("errors");
  const study = await getStudy(id);

  const back = { href: OPS_STUDIES_HREF, label: t("editor.back") };

  if (!study.ok) {
    return (
      <PageContainer size="full">
        <OpsPageHeader title={t("list.title")} back={back} />
        <ErrorState title={t("list.title")} description={localizeError(te, study.error)} />
      </PageContainer>
    );
  }

  const s = study.data;
  return (
    <PageContainer size="full">
      <OpsPageHeader
        back={back}
        title={s.title}
        description={t("editor.meta", { version: s.datasetVersion, run: s.sourceEvalRunId })}
        meta={
          <Badge appearance="tint" color={s.state === "open" ? "informative" : "neutral"} dot>
            {t(`state.${s.state}`)}
          </Badge>
        }
      />
      <div className="flex flex-col gap-4">
        <StudyEditor study={s} />
        <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-2">
          <InviteList studyId={s.studyId} state={s.state} invites={s.invites ?? []} />
          <StudyResultsPanel study={s} />
        </div>
      </div>
    </PageContainer>
  );
}
