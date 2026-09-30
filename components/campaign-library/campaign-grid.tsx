"use client";

import { useState, useTransition } from "react";

import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";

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

// The wide-screen DataGrid is a separate chunk so phones do not load it.
const CampaignTable = dynamic(() => import("./campaign-table"));

function merge(current: CampaignCardData[], next: CampaignCardData[]): CampaignCardData[] {
  const seen = new Set(current.map((item) => item.campaignId));
  return [...current, ...next.filter((item) => !seen.has(item.campaignId))];
}

/**
 * Approved campaigns (FR-035): cards with "Muat lagi" on phones, a Fluent
 * DataGrid with page controls from `md` up. Both views page through the same
 * cursor-loaded list, so paging never duplicates or skips campaigns.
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

  const pageItems = items.slice((page - 1) * CAMPAIGN_PAGE_SIZE, page * CAMPAIGN_PAGE_SIZE);
  const errorBar = error ? (
    <MessageBar intent={error.code === "SEARCH_UNAVAILABLE" ? "warning" : "error"}>
      {localizeError(te, error)}
    </MessageBar>
  ) : null;

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-col gap-3 md:hidden">
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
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
            className="min-h-11 w-full"
            disabled={pending}
            onClick={() => fetchMore()}
          >
            {pending ? t("grid.loading") : t("grid.loadMore")}
          </Button>
        ) : null}
      </div>

      <div className="hidden md:block">
        <CampaignTable
          items={pageItems}
          page={page}
          total={total}
          pending={pending}
          labels={labels}
          onPageChange={goToPage}
        />
        {errorBar ? <div className="mt-3">{errorBar}</div> : null}
      </div>
    </div>
  );
}
