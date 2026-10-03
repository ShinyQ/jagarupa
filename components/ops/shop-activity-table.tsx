import { getLocale, getTranslations } from "next-intl/server";
import Link from "next/link";

import {
  DataTableScrollRegion,
  DataTableShell,
} from "@/components/data/data-table-shell";
import { formatCount } from "@/lib/health/format";
import { formatDateTime } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import { opsAuditHref } from "@/lib/nav/ops-menu";
import type { OperatorTenantRow } from "@/lib/types/health";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { cn } from "@/lib/utils";

import { denseLink, denseTable } from "./dense";

/**
 * Shops by last activity with a link into their audit records, where each
 * seller run links to its trace. Aggregates only, from the per-shop list.
 */
export async function ShopActivityTable({ rows }: { rows: OperatorTenantRow[] }) {
  const [t, tAudit, raw] = await Promise.all([
    getTranslations("ops.tenants"),
    getTranslations("ops.audit"),
    getLocale(),
  ]);
  const locale = isLocale(raw) ? raw : DEFAULT_LOCALE;
  if (rows.length === 0) return null;
  return (
    <DataTableShell title={t("title")} description={t("description")}>
      <DataTableScrollRegion>
        <Table aria-label={t("tableLabel")} className={denseTable}>
          <TableHeader>
            <TableRow>
              <TableHead>{t("tenant")}</TableHead>
              <TableHead className="text-right">{t("runs")}</TableHead>
              <TableHead>{t("lastActivity")}</TableHead>
              <TableHead>
                <span className="sr-only">{tAudit("records")}</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((row) => (
              <TableRow key={row.tenantId}>
                <TableCell className="min-w-48">
                  <span className="block truncate font-semibold text-neutral-fg1">
                    {row.name}
                  </span>
                  <span className="block truncate font-mono text-caption text-neutral-fg3">
                    {row.tenantId}
                  </span>
                </TableCell>
                <TableCell className="text-right">
                  {formatCount(row.runs, locale)}
                </TableCell>
                <TableCell className="whitespace-nowrap text-neutral-fg2">
                  {row.lastActivityAt ? formatDateTime(row.lastActivityAt, locale) : "-"}
                </TableCell>
                <TableCell className="text-right">
                  <Link
                    href={opsAuditHref(row.tenantId)}
                    aria-label={tAudit("openFor", { name: row.name })}
                    className={cn(denseLink, "px-1")}
                  >
                    {tAudit("open")}
                  </Link>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </DataTableScrollRegion>
    </DataTableShell>
  );
}
