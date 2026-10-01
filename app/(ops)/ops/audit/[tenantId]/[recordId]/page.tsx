import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowLeft } from "lucide-react";

import { RecordDetail } from "@/components/audit/record-detail";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ErrorState } from "@/components/ui/error-state";
import { MessageBar } from "@/components/ui/message-bar";
import {
  exportOpsAudit,
  getOpsAuditRecord,
  verifyOpsAuditChain,
} from "@/lib/actions/audit/ops-audit.actions";
import { readSession } from "@/lib/actions/auth/auth.repository";
import { hasPlatformOps } from "@/lib/auth/ops";
import { opsAuditHref, opsTraceHref } from "@/lib/nav/ops-menu";

export async function generateMetadata() {
  const t = await getTranslations("audit");
  return { title: t("recordTitle"), robots: { index: false } };
}

const TENANT = /^t-[a-z0-9-]{3,60}$/;

/**
 * One tenant asset audit record for platform operators, read-only (010 T085,
 * 016 FR-045): exports and chain verification bound to the tenant, plus
 * "Buka trace" when the record carries a run trace id.
 */
export default async function OpsAuditRecordPage({
  params,
}: {
  params: Promise<{ tenantId: string; recordId: string }>;
}) {
  const session = await readSession();
  if (!hasPlatformOps(session)) return null;

  const { tenantId, recordId } = await params;
  const validTenant = TENANT.test(tenantId);
  const [t, tOps] = await Promise.all([getTranslations("audit"), getTranslations("ops.audit")]);
  const record = validTenant ? await getOpsAuditRecord(tenantId, recordId) : null;

  return (
    <PageContainer size="lg">
      <div className="pt-3">
        <Link
          href={opsAuditHref(validTenant ? tenantId : null)}
          className="-ml-2 inline-flex min-h-11 items-center gap-1 rounded-sm px-2 text-body text-brand-foreground outline-hidden focus-ring hover:underline"
        >
          <ArrowLeft aria-hidden strokeWidth={1.5} className="size-4" />
          {t("ops.backToList")}
        </Link>
      </div>
      <PageHeader
        title={t("recordTitle")}
        description={validTenant ? tOps("currentTenant", { tenant: tenantId }) : undefined}
        className="pt-1 md:pt-1"
      />
      <div className="flex flex-col gap-4">
        <MessageBar intent="info">{tOps("readOnly")}</MessageBar>
        {record?.ok ? (
          <RecordDetail
            record={record.data}
            operator={{ traceHref: record.data.run.traceId ? opsTraceHref(record.data.run.runId) : null }}
            verifyAction={verifyOpsAuditChain.bind(null, tenantId)}
            exportAction={exportOpsAudit.bind(null, tenantId)}
          />
        ) : (
          <ErrorState
            title={!record || record.error.code === "NOT_FOUND" ? t("notFound") : t("loadError")}
            className="rounded-lg border border-neutral-stroke2 bg-card"
          />
        )}
      </div>
    </PageContainer>
  );
}
