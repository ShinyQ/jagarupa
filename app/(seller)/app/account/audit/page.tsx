import { getTranslations } from "next-intl/server";

import { hasAuditFilters } from "@/components/audit/audit-filters";
import { ChainVerifyCard } from "@/components/audit/chain-status-badge";
import { RecordList } from "@/components/audit/record-list";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ErrorState } from "@/components/ui/error-state";
import { listAuditRecords } from "@/lib/actions/audit/audit.actions";
import { ACCOUNT_HREF } from "@/lib/nav/seller-menu";
import type { AuditRecordFilters } from "@/lib/types/audit";

export async function generateMetadata() {
  const t = await getTranslations("audit");
  return { title: t("title") };
}

const DATE = /^\d{4}-\d{2}-\d{2}$/;
const TOKEN = /^[A-Za-z0-9][A-Za-z0-9_-]{0,59}$/;

function pick(
  value: string | string[] | undefined,
  pattern: RegExp,
): string | undefined {
  return typeof value === "string" && pattern.test(value) ? value : undefined;
}

/** "Riwayat audit": sealed asset audit records of the shop (010 US3, T052). */
export default async function AuditPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const t = await getTranslations("audit");
  const tAccount = await getTranslations("seller.account");
  const tAll = await getTranslations();
  const rawPage =
    typeof params.page === "string" ? Number.parseInt(params.page, 10) : 1;
  const filters: AuditRecordFilters = {
    from: pick(params.from, DATE),
    to: pick(params.to, DATE),
    brandId: pick(params.brandId, TOKEN),
    channelId: pick(params.channelId, /^[a-z][a-z0-9_]{1,59}$/),
    ruleId: pick(params.ruleId, /^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$/),
    page: Number.isInteger(rawPage) && rawPage > 0 ? rawPage : 1,
  };
  const records = await listAuditRecords(filters);

  const channelMessages = tAll.raw("channels.label") as Record<string, unknown>;
  const channels = Object.entries(channelMessages)
    .filter((entry): entry is [string, string] => typeof entry[1] === "string")
    .map(([id, label]) => ({ id, label }));

  const empty =
    records.ok && records.data.total === 0 && !hasAuditFilters(filters);

  return (
    <PageContainer className="pb-24 md:pb-6">
      <PageHeader
        back={{ href: ACCOUNT_HREF, label: tAccount("title") }}
        title={t("title")}
        description={t("subtitle")}
      />
      <div className="flex flex-col gap-4">
        {records.ok && !empty ? <ChainVerifyCard /> : null}
        {records.ok ? (
          <RecordList
            items={records.data.items}
            page={records.data.page}
            total={records.data.total}
            filters={filters}
            channels={channels}
          />
        ) : (
          <ErrorState
            title={t("loadError")}
            className="rounded-lg border border-neutral-stroke2 bg-card"
          />
        )}
      </div>
    </PageContainer>
  );
}
