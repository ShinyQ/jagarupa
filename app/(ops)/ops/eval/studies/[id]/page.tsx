import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowLeft } from "lucide-react";

import { InviteList } from "@/components/eval/invite-list";
import { StudyEditor, StudyResultsPanel } from "@/components/eval/study-editor";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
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

  const back = (
    <Link
      href={OPS_STUDIES_HREF}
      className="-ml-2 inline-flex min-h-11 items-center gap-1 rounded-sm px-2 text-body text-brand-foreground outline-hidden focus-ring hover:underline"
    >
      <ArrowLeft aria-hidden strokeWidth={1.5} className="size-4" />
      {t("editor.back")}
    </Link>
  );

  if (!study.ok) {
    return (
      <PageContainer size="xl">
        <div className="pt-3">{back}</div>
        <ErrorState title={t("list.title")} description={localizeError(te, study.error)} />
      </PageContainer>
    );
  }

  const s = study.data;
  return (
    <PageContainer size="xl">
      <div className="pt-3">{back}</div>
      <PageHeader
        className="pt-1 md:pt-1"
        title={s.title}
        description={t("editor.meta", { version: s.datasetVersion, run: s.sourceEvalRunId })}
        meta={
          <Badge appearance="tint" color={s.state === "open" ? "brand" : "neutral"}>
            {t(`state.${s.state}`)}
          </Badge>
        }
      />
      <div className="flex flex-col gap-4">
        <StudyEditor study={s} />
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <InviteList studyId={s.studyId} state={s.state} invites={s.invites ?? []} />
          <StudyResultsPanel study={s} />
        </div>
      </div>
    </PageContainer>
  );
}
