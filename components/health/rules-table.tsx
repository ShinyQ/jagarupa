"use client";

import { useTransition } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";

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
import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import { formatCount, formatPercent } from "@/lib/health/format";
import {
  type HealthHrefInput,
  healthViewHref,
} from "@/lib/health/query-params";
import { HEALTH_HREF } from "@/lib/nav/seller-menu";
import type { RulePage } from "@/lib/types/health";

import { SeverityBadge } from "./severity-badge";
import { usePaginationLabels } from "./use-pagination-labels";

export function ruleHref(ruleId: string, view: HealthHrefInput): string {
  return healthViewHref(
    `${HEALTH_HREF}/rules/${encodeURIComponent(ruleId)}`,
    { ...view, page: 1, pageSize: undefined },
  );
}

/**
 * Top violated rules (FR-019): localized title from the rule messages,
 * severity, occurrences, affected runs, fixed-in-post share, seller
 * confirmations and change versus the previous period; 20 per page.
 */
export function RulesTable({
  data,
  view,
}: {
  data: RulePage;
  view: HealthHrefInput;
}) {
  const { locale, ruleTitle } = useHealthLabels();
  const t = useTranslations("health.rules");
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const labels = usePaginationLabels();

  function go(page: number) {
    startTransition(() =>
      router.push(healthViewHref(HEALTH_HREF, { ...view, page }), {
        scroll: false,
      }),
    );
  }

  if (data.total === 0) {
    return (
      <p className="rounded-lg border border-neutral-stroke2 bg-card p-4 text-body text-neutral-fg3">
        {t("empty")}
      </p>
    );
  }

  return (
    <DataTableShell
      footer={
        <PaginationBar
          page={data.page}
          pageSize={data.pageSize}
          totalItems={data.total}
          onPageChange={(page) => go(page)}
          labels={labels}
        />
      }
    >
      <DataTableScrollRegion>
        <Table aria-label={t("tableLabel")} aria-busy={pending || undefined}>
          <TableHeader>
            <TableRow>
              <TableHead>{t("rule")}</TableHead>
              <TableHead>{t("severity")}</TableHead>
              <TableHead className="text-right">{t("occurrences")}</TableHead>
              <TableHead className="text-right">{t("runs")}</TableHead>
              <TableHead className="text-right">{t("fixedInPost")}</TableHead>
              <TableHead className="text-right">{t("confirmations")}</TableHead>
              <TableHead className="text-right">{t("delta")}</TableHead>
              <TableHead>{t("pack")}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.items.map((row) => (
              <TableRow key={row.ruleId}>
                <TableCell className="min-w-56 max-w-80">
                  <Link
                    href={ruleHref(row.ruleId, view)}
                    className="flex min-h-11 flex-col justify-center rounded-sm outline-hidden focus-ring hover:underline"
                  >
                    <span className="line-clamp-2 font-semibold text-brand-foreground">
                      {ruleTitle(row.ruleId)}
                    </span>
                    <span className="font-mono text-caption text-neutral-fg3">
                      {row.ruleId}
                    </span>
                  </Link>
                </TableCell>
                <TableCell>
                  <SeverityBadge severity={row.severity} />
                </TableCell>
                <TableCell className="text-right tabular-nums">
                  {formatCount(row.occurrences, locale)}
                </TableCell>
                <TableCell className="text-right tabular-nums">
                  {formatCount(row.runs, locale)}
                </TableCell>
                <TableCell className="text-right tabular-nums">
                  {formatPercent(row.fixedInPostShare, locale)}
                </TableCell>
                <TableCell className="text-right tabular-nums">
                  {formatCount(row.confirmations, locale)}
                </TableCell>
                <TableCell className="text-right tabular-nums">
                  {row.delta === null
                    ? "-"
                    : `${row.delta > 0 ? "+" : ""}${formatCount(row.delta, locale)}`}
                </TableCell>
                <TableCell className="whitespace-nowrap text-caption text-neutral-fg2">
                  {row.packId ? (
                    <span className="font-mono">
                      {row.packId}
                      {row.packVersions.length > 0
                        ? ` v${row.packVersions.join(", v")}`
                        : ""}
                    </span>
                  ) : (
                    "-"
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
