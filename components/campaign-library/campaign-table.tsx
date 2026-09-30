"use client";

import { useLocale, useTranslations } from "next-intl";
import Link from "next/link";

import { DataTableShell } from "@/components/data/data-table-shell";
import { PaginationBar } from "@/components/data/pagination-bar";
import { AssetThumb } from "@/components/library/asset-thumb";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import type { CampaignLabels } from "@/lib/campaign-library/filters";
import { formatDate } from "@/lib/i18n/format";
import { campaignHref } from "@/lib/nav/seller-menu";
import {
  CAMPAIGN_PAGE_SIZE,
  type CampaignCard as CampaignCardData,
} from "@/lib/types/campaign-library";

import { ChannelTags } from "./campaign-card";
import { appLocale, campaignName, occasionName, scoreText } from "./campaign-meta";

/** Wide-screen campaign list (Fluent DataGrid with page controls, FR-035). */
export default function CampaignTable({
  items,
  page,
  total,
  pending,
  labels,
  onPageChange,
}: {
  items: CampaignCardData[];
  page: number;
  total: number;
  pending: boolean;
  labels: CampaignLabels;
  onPageChange: (page: number) => void;
}) {
  const t = useTranslations("campaignLibrary");
  const locale = appLocale(useLocale());
  return (
    <DataTableShell
      footer={
        <PaginationBar
          page={page}
          pageSize={CAMPAIGN_PAGE_SIZE}
          totalItems={total}
          onPageChange={onPageChange}
          labels={{
            range: (from, to, count) => t("grid.pagination.range", { from, to, total: count }),
            page: (current, pages) => t("grid.pagination.page", { page: current, pages }),
            previous: t("grid.pagination.previous"),
            next: t("grid.pagination.next"),
          }}
        />
      }
    >
      <Table aria-label={t("grid.tableLabel")} aria-busy={pending || undefined}>
        <TableHeader>
          <TableRow>
            <TableHead className="w-16">
              <span className="sr-only">{t("grid.column.cover")}</span>
            </TableHead>
            <TableHead>{t("grid.column.product")}</TableHead>
            <TableHead>{t("grid.column.occasion")}</TableHead>
            <TableHead>{t("grid.column.channels")}</TableHead>
            <TableHead className="text-right">{t("grid.column.assets")}</TableHead>
            <TableHead>{t("grid.column.approvedAt")}</TableHead>
            <TableHead className="text-right">{t("grid.column.score")}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {items.map((campaign) => {
            const name = campaignName(campaign);
            return (
              <TableRow key={campaign.campaignId}>
                <TableCell className="py-1.5">
                  <div className="w-12 overflow-hidden rounded-sm border border-neutral-stroke2">
                    <AssetThumb
                      src={campaign.coverUrl}
                      alt={t("card.coverAlt", { name })}
                      hiddenLabel={t("card.noCover")}
                      className="[&_span]:sr-only"
                    />
                  </div>
                </TableCell>
                <TableCell className="max-w-64">
                  <Link
                    href={campaignHref(campaign.campaignId)}
                    aria-label={t("card.open", { name })}
                    className="inline-flex min-h-11 max-w-full items-center rounded-sm font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
                  >
                    <span className="truncate">{name}</span>
                  </Link>
                </TableCell>
                <TableCell className="text-neutral-fg2">
                  {occasionName(labels, campaign.occasion) ?? t("card.noOccasion")}
                </TableCell>
                <TableCell className="max-w-64">
                  <ChannelTags channelIds={campaign.channelIds} labels={labels} />
                </TableCell>
                <TableCell className="text-right tabular-nums">
                  {campaign.approvedAssetCount}
                </TableCell>
                <TableCell className="whitespace-nowrap tabular-nums">
                  {formatDate(campaign.approvedAt, locale)}
                </TableCell>
                <TableCell className="text-right font-mono tabular-nums">
                  {scoreText(campaign.bestFinalScore)}
                </TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    </DataTableShell>
  );
}
