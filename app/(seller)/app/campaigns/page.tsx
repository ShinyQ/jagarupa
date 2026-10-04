import { getTranslations } from "next-intl/server";

import { CampaignFilters } from "@/components/campaign-library/campaign-filters";
import { CampaignGrid } from "@/components/campaign-library/campaign-grid";
import {
  CampaignsEmptyState,
  type LatestPromo,
} from "@/components/campaign-library/empty-state";
import { LibraryTabs } from "@/components/campaign-library/library-tabs";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { isCampaignKind } from "@/components/runs/run-kind-label";
import { MessageBar } from "@/components/ui/message-bar";
import { listLibraryCampaigns } from "@/lib/actions/campaign-library/campaigns.actions";
import { listRuns } from "@/lib/actions/runs/runs.actions";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { loadCampaignFilterOptions } from "@/lib/campaign-library/filter-options";
import {
  activeCampaignFilterCount,
  labelsFromOptions,
  parseCampaignFilters,
  toCampaignListQuery,
} from "@/lib/campaign-library/filters";
import { localizeError } from "@/lib/i18n/error-message";
import { CAMPAIGN_TOTAL_CAP } from "@/lib/types/campaign-library";

export async function generateMetadata() {
  const t = await getTranslations("campaignLibrary");
  return { title: t("title") };
}

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

/** "Kampanye": approved campaigns with filters, search and cursor paging (011 US3, FR-034 to FR-036). */
export default async function CampaignsPage({
  searchParams,
}: {
  searchParams: SearchParams;
}) {
  const filters = parseCampaignFilters(await searchParams);
  const query = toCampaignListQuery(filters);
  const t = await getTranslations("campaignLibrary");
  const te = await getTranslations("errors");

  const [ctx, options, page] = await Promise.all([
    getTenantContext(),
    loadCampaignFilterOptions(),
    listLibraryCampaigns(query),
  ]);
  if (!ctx.ok) return null;
  const canCreate = ctx.data.permissions.includes("runs.start");
  const filtered =
    activeCampaignFilterCount(filters) > 0 || filters.q.length > 0;
  const labels = labelsFromOptions(options);
  const empty = page.ok && page.data.items.length === 0 && !filtered;
  const latest = empty ? await latestPromo() : null;

  return (
    <PageContainer>
      <PageHeader
        title={t("title")}
        description={t("description")}
        divider={false}
      />
      <LibraryTabs active="campaigns" />

      {empty ? null : (
        <CampaignFilters
          key={JSON.stringify(filters)}
          filters={filters}
          options={options}
        />
      )}

      <div
        className={empty ? "flex flex-col gap-3" : "mt-6 flex flex-col gap-3"}
      >
        {!page.ok ? (
          <MessageBar
            intent={
              page.error.code === "SEARCH_UNAVAILABLE" ? "warning" : "error"
            }
            layout="multiline"
          >
            {page.error.code === "SEARCH_UNAVAILABLE"
              ? localizeError(te, page.error)
              : t("grid.loadError")}
          </MessageBar>
        ) : page.data.items.length === 0 ? (
          filtered ? (
            <p className="rounded-lg border border-neutral-stroke2 bg-card p-4 text-body text-neutral-fg2">
              {t("grid.noResults")}
            </p>
          ) : (
            <CampaignsEmptyState canCreate={canCreate} latest={latest} />
          )
        ) : (
          <>
            <p
              role="status"
              className="text-caption text-neutral-fg3 tabular-nums"
            >
              {page.data.total >= CAMPAIGN_TOTAL_CAP
                ? t("grid.countCapped", { count: CAMPAIGN_TOTAL_CAP })
                : filtered
                  ? t("filters.results", { count: page.data.total })
                  : t("grid.count", { count: page.data.total })}
            </p>
            <CampaignGrid
              key={JSON.stringify(query)}
              initialPage={page.data}
              query={query}
              labels={labels}
            />
          </>
        )}
      </div>
    </PageContainer>
  );
}

/** The newest finished promo, shown in the empty state as the way in. */
async function latestPromo(): Promise<LatestPromo | null> {
  const runs = await listRuns(20);
  if (!runs.ok) return null;
  const run = runs.data.find(
    (item) => isCampaignKind(item.kind) && item.state === "succeeded",
  );
  return run
    ? {
        runId: run.runId,
        title: run.title ?? null,
        thumb: run.heroThumbUrl ?? null,
      }
    : null;
}
