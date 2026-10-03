import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { Users } from "lucide-react";

import { StudyCreateForm } from "@/components/eval/study-editor";
import { PageContainer } from "@/components/layout/page-container";
import { denseLink, denseTable } from "@/components/ops/dense";
import { OpsPageHeader } from "@/components/ops/ops-page-header";
import { DataTableScrollRegion, DataTableShell } from "@/components/data/data-table-shell";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { MessageBar } from "@/components/ui/message-bar";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { listEvalRuns } from "@/lib/actions/ops-eval/list-runs";
import { listStudies } from "@/lib/actions/ops-eval/studies";
import { localizeError } from "@/lib/i18n/error-message";
import { opsStudyHref } from "@/lib/nav/ops-menu";

export async function generateMetadata() {
  const t = await getTranslations("study.list");
  return { title: t("title"), robots: { index: false } };
}

/** Preference studies (FR-051 to FR-055). */
export default async function StudiesPage() {
  const t = await getTranslations("study");
  const te = await getTranslations("errors");
  const [studies, runs] = await Promise.all([listStudies(), listEvalRuns({ suite: "full" })]);
  const sources = runs.ok ? runs.data.items.filter((r) => r.state === "complete") : [];

  return (
    <PageContainer size="xl">
      <OpsPageHeader
        title={t("list.title")}
        description={t("list.description")}
        icon={<Users />}
      />
      <div className="grid grid-cols-1 items-start gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          {!studies.ok ? (
            <MessageBar intent="error">{localizeError(te, studies.error)}</MessageBar>
          ) : (
            <DataTableShell title={t("list.title")}>
              {studies.data.length === 0 ? (
                <EmptyState title={t("list.empty")} description={t("list.description")} size="sm" />
              ) : (
                <DataTableScrollRegion>
                  <Table className={denseTable}>
                    <TableHeader>
                      <TableRow>
                        <TableHead>{t("list.colTitle")}</TableHead>
                        <TableHead>{t("list.colState")}</TableHead>
                        <TableHead className="text-right">{t("list.colRaters")}</TableHead>
                        <TableHead className="text-right">{t("list.colCompleted")}</TableHead>
                        <TableHead>{t("list.colResult")}</TableHead>
                      </TableRow>
                    </TableHeader>
                    <TableBody>
                      {studies.data.map((s) => (
                        <TableRow key={s.studyId}>
                          <TableCell>
                            <Link
                              href={opsStudyHref(s.studyId)}
                              className={denseLink}
                            >
                              {s.title}
                            </Link>
                          </TableCell>
                          <TableCell>
                            <Badge appearance="tint" color={s.state === "open" ? "informative" : "neutral"} dot>
                              {t(`state.${s.state}`)}
                            </Badge>
                          </TableCell>
                          <TableCell className="text-right">{s.raters}</TableCell>
                          <TableCell className="text-right">{s.completedRaters}</TableCell>
                          <TableCell>
                            <Badge appearance="tint" color={s.sufficient ? "success" : "warning"}>
                              {s.sufficient ? t("list.sufficient") : t("list.insufficient")}
                            </Badge>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </DataTableScrollRegion>
              )}
            </DataTableShell>
          )}
        </div>
        <StudyCreateForm sources={sources} />
      </div>
    </PageContainer>
  );
}
