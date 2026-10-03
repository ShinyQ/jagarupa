"use client";

import { useId, useTransition } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";

import {
  DataTableScrollRegion,
  DataTableShell,
} from "@/components/data/data-table-shell";
import { PaginationBar } from "@/components/data/pagination-bar";
import { usePaginationLabels } from "@/components/health/use-pagination-labels";
import { denseLink, denseTable, opsField } from "@/components/ops/dense";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import { formatDateTime } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import {
  formatCount,
  formatIdr,
  formatPercent,
  formatUsd,
} from "@/lib/health/format";
import {
  type HealthHrefInput,
  healthViewHref,
} from "@/lib/health/query-params";
import { OPS_HEALTH_HREF, opsAuditHref } from "@/lib/nav/ops-menu";
import {
  OPS_TENANT_SORTS,
  type OperatorTenantPage,
  type OpsTenantSort,
} from "@/lib/types/health";

/**
 * Aggregate row per tenant (FR-044): runs, credits used this month against
 * the credit pool, month-to-date cost, cost per run, final compliance,
 * safety events and last activity. No tenant content, only numbers.
 */
export function TenantTable({
  data,
  view,
  sort,
}: {
  data: OperatorTenantPage;
  view: HealthHrefInput;
  sort: OpsTenantSort;
}) {
  const { locale, keyLabel } = useHealthLabels();
  const t = useTranslations("ops.tenants");
  const tAudit = useTranslations("ops.audit");
  const router = useRouter();
  const ids = useId();
  const [pending, startTransition] = useTransition();
  const labels = usePaginationLabels();

  function go(next: { page?: number; sort?: OpsTenantSort }) {
    startTransition(() =>
      router.push(
        healthViewHref(OPS_HEALTH_HREF, {
          ...view,
          sort: next.sort ?? sort,
          page: next.page ?? 1,
        }),
        { scroll: false },
      ),
    );
  }

  return (
    <DataTableShell
      toolbar={
        <div className="flex items-center gap-2">
          <label
            htmlFor={`${ids}-sort`}
            className="shrink-0 text-caption font-semibold text-neutral-fg2"
          >
            {t("sortLabel")}
          </label>
          <select
            id={`${ids}-sort`}
            className={cn(opsField, "w-auto min-w-48 text-[14px]")}
            value={sort}
            disabled={pending}
            onChange={(e) => go({ sort: e.target.value as OpsTenantSort })}
          >
            {OPS_TENANT_SORTS.map((value) => (
              <option key={value} value={value}>
                {t(`sort.${value}`)}
              </option>
            ))}
          </select>
        </div>
      }
      footer={
        <PaginationBar
          page={data.page}
          pageSize={data.pageSize}
          totalItems={data.total}
          onPageChange={(page) => go({ page })}
          labels={labels}
        />
      }
    >
      {data.items.length === 0 ? (
        <p className="p-4 text-[14px] leading-5 text-neutral-fg3">
          {t("empty")}
        </p>
      ) : (
        <DataTableScrollRegion>
          <Table
            aria-label={t("tableLabel")}
            aria-busy={pending || undefined}
            className={denseTable}
          >
            <TableHeader>
              <TableRow>
                <TableHead>{t("tenant")}</TableHead>
                <TableHead>{t("plan")}</TableHead>
                <TableHead className="text-right">{t("runs")}</TableHead>
                <TableHead className="text-right">{t("credits")}</TableHead>
                <TableHead className="text-right">{t("mtdCost")}</TableHead>
                <TableHead className="text-right">{t("budget")}</TableHead>
                <TableHead className="text-right">{t("costPerRun")}</TableHead>
                <TableHead className="text-right">{t("finalCompliance")}</TableHead>
                <TableHead className="text-right">{t("safetyEvents")}</TableHead>
                <TableHead>{t("lastActivity")}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.items.map((row) => (
                <TableRow key={row.tenantId}>
                  <TableCell className="min-w-52">
                    <div className="flex items-center justify-between gap-3">
                      <div className="min-w-0">
                        <span className="block truncate font-semibold text-neutral-fg1">
                          {row.name}
                        </span>
                        <span className="block font-mono text-caption text-neutral-fg3">
                          {row.tenantId}
                        </span>
                      </div>
                      <Link
                        href={opsAuditHref(row.tenantId)}
                        aria-label={tAudit("openFor", { name: row.name })}
                        className={cn(denseLink, "shrink-0 px-1 text-caption")}
                      >
                        {tAudit("open")}
                      </Link>
                    </div>
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    {keyLabel(`tenancy.plan.${row.plan}`)}
                  </TableCell>
                  <TableCell className="text-right">
                    {formatCount(row.runs, locale)}
                  </TableCell>
                  <TableCell className="text-right whitespace-nowrap">
                    {t("creditsValue", {
                      used: formatCount(row.creditsUsedMtd, locale),
                      pool: formatCount(row.creditsUsedMtd + row.creditsAvailable, locale),
                    })}
                    <span className="block text-caption text-neutral-fg3">
                      {formatPercent(row.quotaUsedPct, locale)}
                    </span>
                  </TableCell>
                  <TableCell className="text-right whitespace-nowrap">
                    {formatUsd(row.mtdUsd, locale)}
                    <span className="block text-caption text-neutral-fg3">
                      {formatIdr(row.mtdIdr)}
                    </span>
                  </TableCell>
                  <TableCell className="text-right whitespace-nowrap">
                    {formatUsd(row.budgetUsd, locale)}
                  </TableCell>
                  <TableCell className="text-right whitespace-nowrap">
                    {formatUsd(row.costPerRunUsd, locale)}
                  </TableCell>
                  <TableCell className="text-right">
                    {formatPercent(row.finalCompliance, locale)}
                  </TableCell>
                  <TableCell
                    className={
                      row.safetyEvents > 0
                        ? "text-right font-semibold text-status-danger-fg"
                        : "text-right"
                    }
                  >
                    {row.safetyEvents > 0 ? (
                      <span className="inline-flex h-6 items-center rounded-full bg-status-danger-bg px-2.5">
                        {formatCount(row.safetyEvents, locale)}
                      </span>
                    ) : (
                      formatCount(row.safetyEvents, locale)
                    )}
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    {row.lastActivityAt
                      ? formatDateTime(row.lastActivityAt, locale)
                      : "-"}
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
