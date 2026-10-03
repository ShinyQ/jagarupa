import { getLocale, getTranslations } from "next-intl/server";
import Link from "next/link";

import {
  DataTableScrollRegion,
  DataTableShell,
} from "@/components/data/data-table-shell";
import { denseLink, denseTable } from "@/components/ops/dense";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatDateTime } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import { OPS_AUDIT_HREF, opsEvalRunHref, opsTraceHref } from "@/lib/nav/ops-menu";
import { cn } from "@/lib/utils";

import { BRIEF_COLOR } from "./brief-state";

export type RecentRunRow = {
  runId: string;
  evalRunId: string;
  briefId: string;
  engineId: string;
  state: string;
  startedAt: string | null;
};

/**
 * Recent pipeline runs an operator can open as a trace without typing an
 * id: the brief executions of the latest evals (the only cross-tenant run
 * list the api exposes). Seller runs open from a shop's audit records.
 */
export async function RecentRunsTable({
  rows,
  failed,
}: {
  rows: RecentRunRow[];
  failed: boolean;
}) {
  const t = await getTranslations("trace.recent");
  const raw = await getLocale();
  const locale = isLocale(raw) ? raw : DEFAULT_LOCALE;
  const auditLink = (
    <Link href={OPS_AUDIT_HREF} className={cn(denseLink, "text-caption")}>
      {t("auditLink")}
    </Link>
  );

  return (
    <DataTableShell
      title={t("title")}
      description={t("description")}
      headerActions={auditLink}
    >
      {rows.length === 0 ? (
        <EmptyState
          title={failed ? t("loadError") : t("empty")}
          description={t("emptyBody")}
          size="sm"
        />
      ) : (
        <DataTableScrollRegion>
          <Table aria-label={t("title")} className={denseTable}>
            <TableHeader>
              <TableRow>
                <TableHead>{t("colRun")}</TableHead>
                <TableHead>{t("colState")}</TableHead>
                <TableHead>{t("colBrief")}</TableHead>
                <TableHead>{t("colEngine")}</TableHead>
                <TableHead>{t("colSource")}</TableHead>
                <TableHead>{t("colStarted")}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {rows.map((row) => (
                <TableRow key={`${row.evalRunId}-${row.runId}`}>
                  <TableCell>
                    <Link
                      href={opsTraceHref(row.runId)}
                      className={cn(denseLink, "font-mono font-medium")}
                    >
                      {row.runId}
                    </Link>
                  </TableCell>
                  <TableCell>
                    <Badge
                      appearance="tint"
                      color={BRIEF_COLOR[row.state] ?? "neutral"}
                      className="font-mono font-medium"
                    >
                      {row.state}
                    </Badge>
                  </TableCell>
                  <TableCell className="font-mono">{row.briefId}</TableCell>
                  <TableCell className="font-mono">{row.engineId}</TableCell>
                  <TableCell>
                    <Link
                      href={opsEvalRunHref(row.evalRunId)}
                      className={cn(denseLink, "font-mono font-medium")}
                    >
                      {row.evalRunId}
                    </Link>
                  </TableCell>
                  <TableCell className="whitespace-nowrap text-neutral-fg2">
                    {row.startedAt ? formatDateTime(row.startedAt, locale) : "-"}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </DataTableScrollRegion>
      )}
    </DataTableShell>
  );
}
