import { getTranslations } from "next-intl/server";
import { redirect } from "next/navigation";

import { ClipboardCheck } from "lucide-react";

import { ChainVerifyCard } from "@/components/audit/chain-status-badge";
import { RecordList } from "@/components/audit/record-list";
import { PageContainer } from "@/components/layout/page-container";
import { OpsPageHeader } from "@/components/ops/ops-page-header";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { MessageBar } from "@/components/ui/message-bar";
import { listOpsAuditRecords, verifyOpsAuditChain } from "@/lib/actions/audit/ops-audit.actions";
import { readSession } from "@/lib/actions/auth/auth.repository";
import { listOpsTenantHealth } from "@/lib/actions/ops-health/list-tenants";
import { hasPlatformOps } from "@/lib/auth/ops";
import { parseOpsSearchParams } from "@/lib/health/query-params";
import { OPS_AUDIT_HREF, opsAuditHref, opsAuditRecordBase } from "@/lib/nav/ops-menu";
import type { AuditRecordFilters } from "@/lib/types/audit";

export async function generateMetadata() {
  const t = await getTranslations("audit.ops");
  return { title: t("title"), robots: { index: false } };
}

const TENANT = /^t-[a-z0-9-]{3,60}$/;
const DATE = /^\d{4}-\d{2}-\d{2}$/;

function pick(value: string | string[] | undefined, pattern: RegExp): string | undefined {
  return typeof value === "string" && pattern.test(value.trim()) ? value.trim() : undefined;
}

/**
 * Operator audit view (010 FR-042, FR-050, T085; 016 FR-045): one tenant's
 * asset audit records with filters, chain verification and exports,
 * read-only. The tenant is typed or picked from the 013 operator tenant list;
 * a record opens at `/ops/audit/[tenantId]/[recordId]` ("Buka trace" when it
 * carries a run trace id). Every api call is audited as `audit.ops_accessed`
 * in that tenant's chain.
 */
export default async function OpsAuditPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  // Layouts and pages render in parallel: never call the operator paths
  // for a session the layout refuses (it reports the refusal itself).
  const session = await readSession();
  if (!hasPlatformOps(session)) return null;

  const sp = await searchParams;
  const rawTenant = typeof sp.tenant === "string" ? sp.tenant.trim() : "";
  const tenantId = pick(sp.tenant, TENANT);
  const recordId = typeof sp.record === "string" ? sp.record.trim() : "";
  // 016 links (`?tenant=&record=`) open the record page.
  if (tenantId && recordId) redirect(opsAuditHref(tenantId, recordId));

  const [t, tOps, tAll] = await Promise.all([
    getTranslations("audit.ops"),
    getTranslations("ops.audit"),
    getTranslations(),
  ]);
  const rawPage = typeof sp.page === "string" ? Number.parseInt(sp.page, 10) : 1;
  const filters: AuditRecordFilters = {
    from: pick(sp.from, DATE),
    to: pick(sp.to, DATE),
    channelId: pick(sp.channelId, /^[a-z][a-z0-9_]{1,59}$/),
    ruleId: pick(sp.ruleId, /^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$/),
    page: Number.isInteger(rawPage) && rawPage > 0 ? rawPage : 1,
  };

  const [tenants, records] = await Promise.all([
    listOpsTenantHealth(parseOpsSearchParams({}).filters, "mtdUsd", 1, 100),
    tenantId ? listOpsAuditRecords(tenantId, filters) : Promise.resolve(null),
  ]);

  const options = tenants.ok
    ? tenants.data.items.map((row) => ({ id: row.tenantId, label: `${row.name} (${row.tenantId})` }))
    : [];
  const current = options.find((o) => o.id === tenantId);

  const channelMessages = tAll.raw("channels.label") as Record<string, unknown>;
  const channels = Object.entries(channelMessages)
    .filter((entry): entry is [string, string] => typeof entry[1] === "string")
    .map(([id, label]) => ({ id, label }));

  return (
    <PageContainer size="xl">
      <OpsPageHeader title={t("title")} description={t("description")} icon={<ClipboardCheck />} />
      <div className="flex flex-col gap-4">
        <MessageBar intent="info">{tOps("readOnly")}</MessageBar>
        <section className="rounded-lg border border-neutral-stroke2 bg-card p-4 md:px-5">
          <form method="get" action={OPS_AUDIT_HREF} className="flex flex-col gap-2 sm:flex-row sm:items-end">
            <div className="flex min-w-0 flex-1 flex-col gap-1 sm:max-w-md">
              <Label htmlFor="ops-audit-tenant">{t("tenantLabel")}</Label>
              <Input
                id="ops-audit-tenant"
                name="tenant"
                list="ops-audit-tenants"
                defaultValue={tenantId ?? rawTenant}
                placeholder={t("tenantPlaceholder")}
                pattern="t-[a-z0-9\-]{3,60}"
                required
                autoComplete="off"
                className="font-mono"
              />
              <datalist id="ops-audit-tenants">
                {options.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.label}
                  </option>
                ))}
              </datalist>
            </div>
            <Button type="submit" variant="primary">
              {t("show")}
            </Button>
          </form>
          {tenants.ok ? null : (
            <MessageBar intent="warning" className="mt-3">
              {tOps("tenantsError")}
            </MessageBar>
          )}
        </section>

        {!tenantId ? (
          rawTenant ? (
            <ErrorState title={t("tenantNotFound")} className="rounded-lg border border-neutral-stroke2 bg-card" />
          ) : (
            <EmptyState title={t("prompt")} className="rounded-lg border border-neutral-stroke2 bg-card" />
          )
        ) : records && !records.ok && records.error.code === "NOT_FOUND" ? (
          <ErrorState title={t("tenantNotFound")} className="rounded-lg border border-neutral-stroke2 bg-card" />
        ) : (
          <>
            <h2 className="mt-1 text-title3 text-neutral-fg1">
              {tOps("currentTenant", { tenant: current?.label ?? tenantId })}
            </h2>
            <ChainVerifyCard verifyAction={verifyOpsAuditChain.bind(null, tenantId)} />
            <h2 className="mt-1 text-subtitle text-neutral-fg1">{tOps("records")}</h2>
            {records?.ok ? (
              <RecordList
                items={records.data.items}
                page={records.data.page}
                total={records.data.total}
                filters={filters}
                channels={channels}
                basePath={OPS_AUDIT_HREF}
                recordHrefBase={opsAuditRecordBase(tenantId)}
                extraParams={{ tenant: tenantId }}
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
