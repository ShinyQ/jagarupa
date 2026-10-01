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
import { formatDateTime } from "@/lib/i18n/format";
import {
  type HealthHrefInput,
  healthViewHref,
} from "@/lib/health/query-params";
import { studioRunHref } from "@/lib/nav/seller-menu";
import type {
  FilterOption,
  OccurrencePage,
  RuleOccurrence,
} from "@/lib/types/health";
import { COMPOSED_ASSET_ID_PATTERN } from "@/lib/types/listing-pack";

import { SeverityBadge } from "./severity-badge";
import { usePaginationLabels } from "./use-pagination-labels";

const RUN_ID = /^[A-Za-z0-9_-]{6,80}$/;
const LINK =
  "inline-flex min-h-11 items-center whitespace-nowrap rounded-sm text-body text-brand-foreground outline-hidden focus-ring hover:underline";

/** Composed asset view of 009: the listing pack of the run, scrolled to the asset. */
function assetHref(occurrence: RuleOccurrence): string | null {
  const id = occurrence.composedAssetId;
  if (!id || !COMPOSED_ASSET_ID_PATTERN.test(id) || !RUN_ID.test(occurrence.runId)) {
    return null;
  }
  return `${studioRunHref(occurrence.runId)}/pack#${encodeURIComponent(id)}`;
}

/**
 * Occurrences of one rule (FR-020): date, brand, channel, engine, stage and
 * status with links to the run, the composed asset and the sealed audit
 * record; a missing target reads "belum tersedia" (US2 scenario 4).
 */
export function OccurrenceTable({
  ruleId,
  data,
  view,
  channels = [],
  engines = [],
}: {
  ruleId: string;
  data: OccurrencePage;
  view: HealthHrefInput;
  channels?: FilterOption[];
  engines?: FilterOption[];
}) {
  const { locale, optionLabel } = useHealthLabels();
  const t = useTranslations("health.occurrences");
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const labels = usePaginationLabels();
  const channelById = new Map(channels.map((c) => [c.id, c]));
  const engineById = new Map(engines.map((e) => [e.id, e]));
  const pathname = `/app/health/rules/${encodeURIComponent(ruleId)}`;

  function go(page: number) {
    startTransition(() =>
      router.push(healthViewHref(pathname, { ...view, page }), {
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

  const unavailable = (
    <span className="whitespace-nowrap text-caption text-neutral-fg3">
      {t("unavailable")}
    </span>
  );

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
        <Table aria-label={t("tableLabel")} aria-busy={pending || undefined}>
          <TableHeader>
            <TableRow>
              <TableHead>{t("date")}</TableHead>
              <TableHead>{t("brand")}</TableHead>
              <TableHead>{t("channel")}</TableHead>
              <TableHead>{t("engine")}</TableHead>
              <TableHead>{t("stage")}</TableHead>
              <TableHead>{t("status")}</TableHead>
              <TableHead>{t("severity")}</TableHead>
              <TableHead>{t("run")}</TableHead>
              <TableHead>{t("asset")}</TableHead>
              <TableHead>{t("audit")}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.items.map((row, i) => {
              const asset = assetHref(row);
              return (
                <TableRow key={`${row.runId}-${row.occurredAt}-${i}`}>
                  <TableCell className="whitespace-nowrap tabular-nums">
                    {formatDateTime(row.occurredAt, locale)}
                  </TableCell>
                  <TableCell className="max-w-40 truncate">
                    {row.brandName ?? row.brandId ?? "-"}
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    {row.channelId
                      ? optionLabel(channelById.get(row.channelId), row.channelId)
                      : "-"}
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    {row.engineId
                      ? optionLabel(engineById.get(row.engineId), row.engineId)
                      : "-"}
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    {t(`stageValue.${row.stage}`)}
                  </TableCell>
                  <TableCell className="whitespace-nowrap">
                    {t(`statusValue.${row.status}`)}
                  </TableCell>
                  <TableCell>
                    <SeverityBadge severity={row.severity} />
                  </TableCell>
                  <TableCell>
                    {RUN_ID.test(row.runId) ? (
                      <Link href={studioRunHref(row.runId)} className={LINK}>
                        {t("openRun")}
                      </Link>
                    ) : (
                      unavailable
                    )}
                  </TableCell>
                  <TableCell>
                    {asset ? (
                      <Link href={asset} className={LINK}>
                        {t("openAsset")}
                      </Link>
                    ) : (
                      unavailable
                    )}
                  </TableCell>
                  <TableCell>
                    {row.auditRecordId ? (
                      <span
                        className="whitespace-nowrap text-caption text-neutral-fg3"
                        title={row.auditRecordId}
                      >
                        {t("auditSealed")}
                      </span>
                    ) : (
                      unavailable
                    )}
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
