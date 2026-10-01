"use client";

import { useTransition } from "react";

import Link from "next/link";
import { useRouter } from "next/navigation";

import { useTranslations } from "next-intl";

import {
  DataTableScrollRegion,
  DataTableShell,
} from "@/components/data/data-table-shell";
import { PaginationBar } from "@/components/data/pagination-bar";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  type HealthHrefInput,
  safetyEventsHref,
} from "@/lib/health/query-params";
import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import { formatDateTime } from "@/lib/i18n/format";
import { HEALTH_SAFETY_HREF } from "@/lib/nav/health-menu";
import { studioRunHref } from "@/lib/nav/seller-menu";
import type { SafetyEventFilters, SafetyEventPage } from "@/lib/types/health";

import { usePaginationLabels } from "./use-pagination-labels";

const RUN_ID = /^[A-Za-z0-9_-]{6,80}$/;
const LINK =
  "inline-flex min-h-11 items-center whitespace-nowrap rounded-sm text-body text-brand-foreground outline-hidden focus-ring hover:underline";

/**
 * Safety events drill-down (FR-018): date, source and severity, each row
 * opening the run in the Studio; input gate refusals without a run read
 * "tanpa proses".
 */
export function SafetyEventsTable({
  data,
  view,
  safety,
}: {
  data: SafetyEventPage;
  view: HealthHrefInput;
  safety: SafetyEventFilters;
}) {
  const { locale, keyLabel } = useHealthLabels();
  const t = useTranslations("health.safety");
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const labels = usePaginationLabels();

  function go(page: number) {
    startTransition(() =>
      router.push(
        safetyEventsHref(HEALTH_SAFETY_HREF, { ...view, page }, safety),
        { scroll: false },
      ),
    );
  }

  if (data.total === 0) {
    return (
      <p className="rounded-lg border border-neutral-stroke2 bg-card p-4 text-body text-neutral-fg3">
        {t("events.empty")}
      </p>
    );
  }

  const severityLabel = (key: string) =>
    /^\d+$/.test(key)
      ? t("severityLevel", { level: key })
      : keyLabel(`health.safety.severity.${key}`);

  return (
    <DataTableShell
      footer={
        <PaginationBar
          page={data.page}
          pageSize={data.pageSize}
          totalItems={data.total}
          onPageChange={go}
          labels={labels}
        />
      }
    >
      <DataTableScrollRegion>
        <Table
          aria-label={t("events.tableLabel")}
          aria-busy={pending || undefined}
        >
          <TableHeader>
            <TableRow>
              <TableHead>{t("events.date")}</TableHead>
              <TableHead>{t("events.source")}</TableHead>
              <TableHead>{t("events.severity")}</TableHead>
              <TableHead>{t("events.run")}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.items.map((row, i) => (
              <TableRow
                key={`${row.source}-${row.runId ?? "none"}-${row.subjectId ?? i}`}
              >
                <TableCell className="whitespace-nowrap tabular-nums">
                  {formatDateTime(row.occurredAt, locale)}
                </TableCell>
                <TableCell className="whitespace-nowrap">
                  {keyLabel(`health.safety.source.${row.source}`)}
                </TableCell>
                <TableCell className="whitespace-nowrap">
                  {severityLabel(row.severity)}
                </TableCell>
                <TableCell>
                  {row.runId && RUN_ID.test(row.runId) ? (
                    <Link href={studioRunHref(row.runId)} className={LINK}>
                      {t("events.openRun")}
                    </Link>
                  ) : (
                    <span className="text-caption whitespace-nowrap text-neutral-fg3">
                      {t("events.noRun")}
                    </span>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </DataTableScrollRegion>
    </DataTableShell>
  );
}
