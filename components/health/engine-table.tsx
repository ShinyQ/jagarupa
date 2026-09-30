import type { ReactNode } from "react";

import { useTranslations } from "next-intl";

import {
  DataTableScrollRegion,
  DataTableShell,
} from "@/components/data/data-table-shell";
import { Badge } from "@/components/ui/badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import {
  formatCount,
  formatDecimal,
  formatIdr,
  formatPercent,
  formatSeconds,
  formatUsd,
} from "@/lib/health/format";
import type { EngineRow, FilterOption } from "@/lib/types/health";

/**
 * Per image engine breakdown (FR-029): images by serving engine, runs by
 * final served engine, fallbacks and throttling; preview engines labelled.
 */
export function EngineTable({
  items,
  engines = [],
}: {
  items: EngineRow[];
  engines?: FilterOption[];
}) {
  const { locale, optionLabel } = useHealthLabels();
  const t = useTranslations("health.engines");
  const byId = new Map(engines.map((e) => [e.id, e]));

  if (items.length === 0) {
    return (
      <p className="rounded-lg border border-neutral-stroke2 bg-card p-4 text-body text-neutral-fg3">
        {t("empty")}
      </p>
    );
  }

  return (
    <DataTableShell description={t("fromLedger")}>
      <DataTableScrollRegion>
        <Table aria-label={t("tableLabel")}>
          <TableHeader>
            <TableRow>
              <TableHead>{t("engine")}</TableHead>
              <TableHead className="text-right">{t("runs")}</TableHead>
              <TableHead className="text-right">{t("images")}</TableHead>
              <TableHead className="text-right">{t("firstPass")}</TableHead>
              <TableHead className="text-right">{t("final")}</TableHead>
              <TableHead className="text-right">{t("slopMean")}</TableHead>
              <TableHead className="text-right">{t("render")}</TableHead>
              <TableHead className="text-right">{t("costPerImage")}</TableHead>
              <TableHead className="text-right">{t("costPerRun")}</TableHead>
              <TableHead className="text-right">{t("fallbacks")}</TableHead>
              <TableHead className="text-right">{t("throttled")}</TableHead>
              <TableHead className="text-right">{t("safetyDiscards")}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.map((row) => (
              <TableRow key={row.engineId}>
                <TableCell className="min-w-40">
                  <span className="flex flex-wrap items-center gap-1.5">
                    <span className="font-semibold text-neutral-fg1">
                      {optionLabel(byId.get(row.engineId), row.engineId)}
                    </span>
                    {row.preview ? (
                      <Badge variant="warning" size="sm">
                        {t("preview")}
                      </Badge>
                    ) : null}
                  </span>
                </TableCell>
                <Num>{formatCount(row.runs, locale)}</Num>
                <Num>{formatCount(row.images, locale)}</Num>
                <Num>{formatPercent(row.firstPass, locale)}</Num>
                <Num>{formatPercent(row.final, locale)}</Num>
                <Num>{formatDecimal(row.slopMean, locale, 1)}</Num>
                <Num>
                  {formatSeconds(row.renderP50Ms, locale)} /{" "}
                  {formatSeconds(row.renderP95Ms, locale)}
                </Num>
                <Num>
                  {formatIdr(row.costPerImageIdr)}
                  <span className="block text-caption text-neutral-fg3">
                    {formatUsd(row.costPerImageUsd, locale)}
                  </span>
                </Num>
                <Num>
                  {formatIdr(row.costPerRunIdr)}
                  <span className="block text-caption text-neutral-fg3">
                    {formatUsd(row.costPerRunUsd, locale)}
                  </span>
                </Num>
                <Num>{formatCount(row.fallbacks, locale)}</Num>
                <Num>{formatCount(row.throttled, locale)}</Num>
                <Num>{formatCount(row.safetyDiscards, locale)}</Num>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </DataTableScrollRegion>
    </DataTableShell>
  );
}

function Num({ children }: { children: ReactNode }) {
  return (
    <TableCell className="text-right whitespace-nowrap tabular-nums">
      {children}
    </TableCell>
  );
}
