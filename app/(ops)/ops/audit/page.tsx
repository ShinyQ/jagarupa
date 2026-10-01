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
    </PageContainer>
  );
}
