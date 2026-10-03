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
import { denseTable } from "@/components/ops/dense";
import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import { formatCount, formatPercent, formatSeconds } from "@/lib/health/format";
import type { EngineQuotaRow } from "@/lib/types/health";

/** Image quota usage per engine: requests, peak RPM versus limit, throttling (FR-045). */
export function EngineQuotaTable({ items }: { items: EngineQuotaRow[] }) {
  const { locale } = useHealthLabels();
  const t = useTranslations("ops.engines");
  if (items.length === 0) {
    return (
      <p className="rounded-lg border border-neutral-stroke2 bg-card p-4 text-dense text-neutral-fg3">
        {t("empty")}
      </p>
    );
  }
  return (
    <DataTableShell>
      <DataTableScrollRegion>
        <Table aria-label={t("tableLabel")} className={denseTable}>
          <TableHeader>
            <TableRow>
              <TableHead>{t("engine")}</TableHead>
              <TableHead className="text-right">{t("requests")}</TableHead>
              <TableHead className="text-right">{t("peakRpm")}</TableHead>
              <TableHead className="text-right">{t("throttledShare")}</TableHead>
              <TableHead className="text-right">{t("fallbacks")}</TableHead>
              <TableHead className="text-right">{t("queueP95")}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.map((row) => {
              const near =
                row.limitRpm !== null && row.limitRpm > 0
                  ? row.peakRpm / row.limitRpm >= 0.8
                  : false;
              return (
                <TableRow key={row.engineId}>
                  <TableCell>
                    <span className="flex flex-wrap items-center gap-1.5">
                      <span className="font-mono text-[13px] whitespace-nowrap">{row.engineId}</span>
                      {row.preview ? (
                        <Badge variant="warning" size="sm">
                          {t("preview")}
                        </Badge>
                      ) : null}
                    </span>
                  </TableCell>
                  <TableCell className="text-right metric">
                    {formatCount(row.requests, locale)}
                  </TableCell>
                  <TableCell
                    className={
                      near
                        ? "text-right font-semibold text-status-danger-fg metric"
                        : "text-right metric"
                    }
                  >
                    {row.limitRpm === null
                      ? formatCount(row.peakRpm, locale)
                      : t("peakOfLimit", {
                          peak: formatCount(row.peakRpm, locale),
                          limit: formatCount(row.limitRpm, locale),
                        })}
                  </TableCell>
                  <TableCell className="text-right metric">
                    {formatPercent(row.throttledShare, locale, 1)}
                  </TableCell>
                  <TableCell className="text-right metric">
                    {formatCount(row.fallbacks, locale)}
                  </TableCell>
                  <TableCell className="text-right metric">
                    {formatSeconds(row.queueP95Ms, locale)}
                  </TableCell>
                </TableRow>
              );
            })}
          </TableBody>
        </Table>
      </DataTableScrollRegion>
    </DataTableShell>
  );
}
