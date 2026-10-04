"use client";

import { useState, useTransition } from "react";

import dynamic from "next/dynamic";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { listLibraryCampaigns } from "@/lib/actions/campaign-library/campaigns.actions";
import type { CampaignLabels } from "@/lib/campaign-library/filters";
import { localizeError } from "@/lib/i18n/error-message";
import {
  CAMPAIGN_PAGE_SIZE,
  type CampaignCard as CampaignCardData,
  type CampaignListQuery,
  type CampaignPage,
} from "@/lib/types/campaign-library";

import { CampaignCard } from "./campaign-card";

// Lazy: the page-size menu pulls in Radix menu + popper, which would push the
// route over the FR-032 first-load budget. Pagination shows below the grid.
const PaginationBar = dynamic(() =>
  import("@/components/data/pagination-bar").then((m) => m.PaginationBar),
);

const GRID =
  "grid grid-cols-2 gap-x-3 gap-y-5 sm:grid-cols-3 md:gap-x-4 lg:grid-cols-4";

function merge(
  current: CampaignCardData[],
  next: CampaignCardData[],
): CampaignCardData[] {
  const seen = new Set(current.map((item) => item.campaignId));
  return [...current, ...next.filter((item) => !seen.has(item.campaignId))];
}

/**
 * Approved campaigns (FR-035): photo-led cards with "Muat lagi" on phones and
 * page controls from `md` up. Both views page through the same cursor-loaded
 * list, so paging never duplicates or skips campaigns.
 */
export function CampaignGrid({
  initialPage,
  query,
  labels,
}: {
  initialPage: CampaignPage;
  query: CampaignListQuery;
  labels: CampaignLabels;
}) {
  const t = useTranslations("campaignLibrary");
  const te = useTranslations("errors");
  const [items, setItems] = useState(initialPage.items);
  const [cursor, setCursor] = useState(initialPage.nextCursor || "");
  const [page, setPage] = useState(1);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();
  const total = Math.max(initialPage.total, items.length);

  function fetchMore(onLoaded?: (loaded: CampaignCardData[]) => void) {
    if (!cursor) return;
    setError(null);
    startTransition(async () => {
      const result = await listLibraryCampaigns({ ...query, cursor });
      if (!result.ok) {
        setError(result.error);
        return;
      }
      const next = merge(items, result.data.items);
      setItems(next);
      setCursor(result.data.nextCursor || "");
      onLoaded?.(next);
    });
  }

  function goToPage(target: number) {
    if (target * CAMPAIGN_PAGE_SIZE <= items.length || !cursor) {
      setPage(target);
      return;
    }
    fetchMore(() => setPage(target));
  }

  const pageItems = items.slice(
    (page - 1) * CAMPAIGN_PAGE_SIZE,
    page * CAMPAIGN_PAGE_SIZE,
  );
  const errorBar = error ? (
    <MessageBar
      intent={error.code === "SEARCH_UNAVAILABLE" ? "warning" : "error"}
    >
      {localizeError(te, error)}
    </MessageBar>
  ) : null;

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-col gap-4 md:hidden">
        <ul className={GRID}>
          {items.map((campaign) => (
            <li key={campaign.campaignId} className="flex">
              <CampaignCard campaign={campaign} labels={labels} />
            </li>
          ))}
        </ul>
        {errorBar}
        {cursor ? (
          <Button
            type="button"
            variant="outline"
            size="lg"
            className="w-full"
            disabled={pending}
            onClick={() => fetchMore()}
          >
            {pending ? t("grid.loading") : t("grid.loadMore")}
          </Button>
        ) : null}
      </div>

      <div className="hidden flex-col gap-4 md:flex">
        <ul className={GRID} aria-busy={pending || undefined}>
          {pageItems.map((campaign) => (
            <li key={campaign.campaignId} className="flex">
              <CampaignCard campaign={campaign} labels={labels} />
            </li>
          ))}
        </ul>
        {errorBar}
        <div className="overflow-hidden rounded-lg border border-neutral-stroke2 bg-card">
          <PaginationBar
            className="border-t-0"
            page={page}
            pageSize={CAMPAIGN_PAGE_SIZE}
            totalItems={total}
            onPageChange={goToPage}
            labels={{
              range: (from, to, count) =>
                t("grid.pagination.range", { from, to, total: count }),
              page: (current, pages) =>
                t("grid.pagination.page", { page: current, pages }),
              previous: t("grid.pagination.previous"),
              next: t("grid.pagination.next"),
            }}
          />
        </div>
      </div>
    </div>
  );
}
