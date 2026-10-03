import Link from "next/link";

import { ArrowLeft } from "lucide-react";
import { getTranslations } from "next-intl/server";

import { ChainVerifyCard } from "@/components/audit/chain-status-badge";
import { RecordList } from "@/components/audit/record-list";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ErrorState } from "@/components/ui/error-state";
import { listAuditRecords } from "@/lib/actions/audit/audit.actions";
import type { AuditRecordFilters } from "@/lib/types/audit";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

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

  return (
    <PageContainer size="lg" className="pb-24 md:pb-6">
      <div className="pt-3">
        <Link
          href="/app/account"
          className="-ml-2 inline-flex min-h-11 items-center gap-1.5 rounded-md px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover motion-reduce:transition-none"
        >
          <ArrowLeft aria-hidden strokeWidth={ICON_STROKE} className="size-[18px]" />
          {tAccount("title")}
        </Link>
      </div>
      <PageHeader
        title={t("title")}
        description={t("subtitle")}
        className="pt-1 md:pt-1"
      />
      <div className="flex flex-col gap-4">
        <ChainVerifyCard />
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
