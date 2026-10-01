import { getLocale, getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowLeft } from "lucide-react";

import { RecordDetail } from "@/components/audit/record-detail";
import { DataTableShell } from "@/components/data/data-table-shell";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { MessageBar } from "@/components/ui/message-bar";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { getOpsAuditRecord, listOpsAuditRecords } from "@/lib/actions/audit/ops-audit.actions";
import { formatDateTime } from "@/lib/i18n/format";
import { isLocale } from "@/lib/i18n/locale";
import { opsAuditHref, opsTraceHref } from "@/lib/nav/ops-menu";
import { AUDIT_PAGE_SIZE } from "@/lib/types/audit";

export async function generateMetadata() {
  const t = await getTranslations("audit.ops");
  return { title: t("title"), robots: { index: false } };
}

function param(value: string | string[] | undefined): string {
  return typeof value === "string" ? value.trim() : "";
}

const backLinkClass =
  "-ml-2 inline-flex min-h-11 items-center gap-1 rounded-sm px-2 text-body text-brand-foreground outline-hidden focus-ring hover:underline";

/**
 * Operator audit view (010 FR-050, 016 FR-045): read-only records of one
 * tenant; a record with a run trace id offers "Buka trace". Every api call is
 * audited as `audit.ops_accessed` in that tenant's chain.
import { getTranslations } from "next-intl/server";

import { ScrollText } from "lucide-react";

import { ChainVerifyCard } from "@/components/audit/chain-status-badge";
import { RecordList } from "@/components/audit/record-list";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/error-state";
import { inputClassName } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { MessageBar } from "@/components/ui/message-bar";
import { readSession } from "@/lib/actions/auth/auth.repository";
import { listOperatorAuditRecords } from "@/lib/actions/ops-audit/list-records";
import { verifyOperatorAuditChain } from "@/lib/actions/ops-audit/verify-chain";
import { listOpsTenantHealth } from "@/lib/actions/ops-health/list-tenants";
import { parseOpsSearchParams } from "@/lib/health/query-params";
import { OPS_AUDIT_HREF, opsAuditRecordBase } from "@/lib/nav/ops-menu";
import type { AuditRecordFilters } from "@/lib/types/audit";
import { cn } from "@/lib/utils";

export async function generateMetadata() {
  const t = await getTranslations("ops.audit");
  return { title: t("title") };
}

const TENANT = /^t-[a-z0-9-]{3,60}$/;
const DATE = /^\d{4}-\d{2}-\d{2}$/;

function pick(value: string | string[] | undefined, pattern: RegExp): string | undefined {
  return typeof value === "string" && pattern.test(value) ? value : undefined;
}

/**
 * Operator audit (010 T085, FR-042, FR-050): one tenant's asset audit records,
 * chain verification and exports, read-only. The tenant comes from the 013
 * operator tenant list; every call is audited by the api as `audit.ops_accessed`.
 */
export default async function OpsAuditPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const sp = await searchParams;
  const tenantId = param(sp.tenant);
  const recordId = param(sp.record);
  const page = Math.max(1, Number.parseInt(param(sp.page), 10) || 1);
  const t = await getTranslations("audit");
  const rawLocale = await getLocale();
  const locale = isLocale(rawLocale) ? rawLocale : "id";

  if (tenantId && recordId) {
    const record = await getOpsAuditRecord(tenantId, recordId);
    return (
      <PageContainer size="lg">
        <div className="pt-3">
          <Link href={opsAuditHref(tenantId)} className={backLinkClass}>
            <ArrowLeft aria-hidden strokeWidth={1.5} className="size-4" />
            {t("ops.backToList")}
          </Link>
        </div>
        <PageHeader title={t("recordTitle")} className="pt-1 md:pt-1" />
        {record.ok ? (
          <RecordDetail
            record={record.data}
            operator={{ traceHref: record.data.run.traceId ? opsTraceHref(record.data.run.runId) : null }}
          />
        ) : (
          <MessageBar intent="error">{record.error.code === "NOT_FOUND" ? t("notFound") : t("loadError")}</MessageBar>
        )}
      </PageContainer>
    );
  }

  const list = tenantId ? await listOpsAuditRecords(tenantId, page) : null;
  const pages = list?.ok ? Math.max(1, Math.ceil(list.data.total / AUDIT_PAGE_SIZE)) : 1;

  return (
    <PageContainer size="lg">
      <PageHeader title={t("ops.title")} description={t("ops.description")} />
      <form action={opsAuditHref()} method="get" className="mb-4 flex flex-col gap-2 sm:flex-row sm:items-end">
        <div className="flex min-w-0 flex-1 flex-col gap-1">
          <Label htmlFor="ops-audit-tenant">{t("ops.tenantLabel")}</Label>
          <Input
            id="ops-audit-tenant"
            name="tenant"
            defaultValue={tenantId}
            placeholder={t("ops.tenantPlaceholder")}
            pattern="t-[a-z0-9\-]{3,60}"
            required
            className="font-mono"
          />
        </div>
        <Button type="submit" className="min-h-11">
          {t("ops.show")}
        </Button>
      </form>

      {!list ? (
        <EmptyState title={t("ops.prompt")} className="rounded-lg border border-neutral-stroke2 bg-card" />
      ) : !list.ok ? (
        <MessageBar intent="error">{list.error.code === "NOT_FOUND" ? t("ops.tenantNotFound") : t("loadError")}</MessageBar>
      ) : (
        <DataTableShell
          footer={
            pages > 1 ? (
              <div className="flex items-center justify-between gap-2 px-4 py-2 text-caption text-neutral-fg2">
                <span>{t("pagination.page", { page: list.data.page, pages })}</span>
                <span className="flex gap-2">
                  {list.data.page > 1 ? (
                    <Link href={opsAuditHref(tenantId, null, list.data.page - 1)} className={backLinkClass}>
                      {t("pagination.previous")}
                    </Link>
                  ) : null}
                  {list.data.page < pages ? (
                    <Link href={opsAuditHref(tenantId, null, list.data.page + 1)} className={backLinkClass}>
                      {t("pagination.next")}
                    </Link>
                  ) : null}
                </span>
              </div>
            ) : undefined
          }
        >
          {list.data.items.length === 0 ? (
            <p className="p-4 text-body text-neutral-fg2">{t("empty")}</p>
          ) : (
            <Table aria-label={t("ops.title")}>
              <TableHeader>
                <TableRow>
                  <TableHead>{t("fields.recordId")}</TableHead>
                  <TableHead>{t("fields.runId")}</TableHead>
                  <TableHead>{t("columns.channel")}</TableHead>
                  <TableHead>{t("columns.sealedAt")}</TableHead>
                  <TableHead className="text-right">{t("columns.seq")}</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {list.data.items.map((item) => (
                  <TableRow key={item.recordId}>
                    <TableCell className="font-mono text-caption">
                      <Link
                        href={opsAuditHref(tenantId, item.recordId)}
                        className="rounded-sm text-brand-foreground outline-hidden focus-ring hover:underline"
                      >
                        {item.recordId}
                      </Link>
                    </TableCell>
                    <TableCell className="font-mono text-caption">{item.runId}</TableCell>
                    <TableCell className="font-mono text-caption">{item.channelId}</TableCell>
                    <TableCell>{formatDateTime(item.sealedAt, locale)}</TableCell>
                    <TableCell className="text-right font-mono text-caption">{item.seq}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </DataTableShell>
      )}
  // The layout refuses non-operators; never call the operator paths for them.
  const session = await readSession();
  if (!session?.platformOps || session.demo) return null;

  const params = await searchParams;
  const tenantId = pick(params.tenantId, TENANT);
  const [t, tAll] = await Promise.all([getTranslations("ops.audit"), getTranslations()]);
  const rawPage = typeof params.page === "string" ? Number.parseInt(params.page, 10) : 1;
  const filters: AuditRecordFilters = {
    from: pick(params.from, DATE),
    to: pick(params.to, DATE),
    channelId: pick(params.channelId, /^[a-z][a-z0-9_]{1,59}$/),
    ruleId: pick(params.ruleId, /^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$/),
    page: Number.isInteger(rawPage) && rawPage > 0 ? rawPage : 1,
  };

  const [tenants, records] = await Promise.all([
    listOpsTenantHealth(parseOpsSearchParams({}).filters, "mtdUsd", 1, 100),
    tenantId ? listOperatorAuditRecords(tenantId, filters) : Promise.resolve(null),
  ]);

  const options = tenants.ok
    ? tenants.data.items.map((row) => ({ id: row.tenantId, label: `${row.name} (${row.tenantId})` }))
    : [];
  if (tenantId && !options.some((o) => o.id === tenantId)) {
    options.unshift({ id: tenantId, label: tenantId });
  }
  const current = options.find((o) => o.id === tenantId);

  const channelMessages = tAll.raw("channels.label") as Record<string, unknown>;
  const channels = Object.entries(channelMessages)
    .filter((entry): entry is [string, string] => typeof entry[1] === "string")
    .map(([id, label]) => ({ id, label }));

  return (
    <PageContainer size="lg">
      <PageHeader title={t("title")} description={t("intro")} icon={<ScrollText />} />
      <div className="flex flex-col gap-4">
        <MessageBar intent="info">{t("readOnly")}</MessageBar>
        <section className="rounded-lg border border-neutral-stroke2 bg-card p-4">
          <form method="get" action={OPS_AUDIT_HREF} className="flex flex-col gap-2 sm:flex-row sm:items-end">
            <div className="flex min-w-0 flex-1 flex-col gap-1">
              <Label htmlFor="ops-audit-tenant" className="text-caption">
                {t("tenant")}
              </Label>
              <select
                id="ops-audit-tenant"
                name="tenantId"
                required
                defaultValue={tenantId ?? ""}
                className={cn(inputClassName, "min-h-11")}
              >
                <option value="" disabled>
                  {t("pickTenant")}
                </option>
                {options.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.label}
                  </option>
                ))}
              </select>
            </div>
            <Button type="submit" className="min-h-11">
              {t("show")}
            </Button>
          </form>
          {tenants.ok ? null : (
            <MessageBar intent="warning" className="mt-3">
              {t("tenantsError")}
            </MessageBar>
          )}
        </section>

        {!tenantId ? (
          <p className="text-body text-neutral-fg2">{t("noTenant")}</p>
        ) : records && !records.ok && records.error.code === "NOT_FOUND" ? (
          <ErrorState title={t("invalidTenant")} className="rounded-lg border border-neutral-stroke2 bg-card" />
        ) : (
          <>
            <h2 className="text-subtitle font-semibold text-neutral-fg1">
              {t("currentTenant", { tenant: current?.label ?? tenantId })}
            </h2>
            <ChainVerifyCard verifyAction={verifyOperatorAuditChain.bind(null, tenantId)} />
            <h2 className="text-subtitle font-semibold text-neutral-fg1">{t("records")}</h2>
            {records?.ok ? (
              <RecordList
                items={records.data.items}
                page={records.data.page}
                total={records.data.total}
                filters={filters}
                channels={channels}
                basePath={OPS_AUDIT_HREF}
                recordHrefBase={opsAuditRecordBase(tenantId)}
                extraParams={{ tenantId }}
              />
            ) : (
              <ErrorState
                title={tAll("audit.loadError")}
                className="rounded-lg border border-neutral-stroke2 bg-card"
              />
            )}
          </>
        )}
      </div>
    </PageContainer>
  );
}
