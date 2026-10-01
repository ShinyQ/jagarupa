import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowLeft } from "lucide-react";

import { RecordDetail } from "@/components/audit/record-detail";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ErrorState } from "@/components/ui/error-state";
import { MessageBar } from "@/components/ui/message-bar";
import { readSession } from "@/lib/actions/auth/auth.repository";
import { exportOperatorAudit } from "@/lib/actions/ops-audit/export-audit";
import { getOperatorAuditRecord } from "@/lib/actions/ops-audit/get-record";
import { verifyOperatorAuditChain } from "@/lib/actions/ops-audit/verify-chain";
import { OPS_AUDIT_HREF, opsAuditHref } from "@/lib/nav/ops-menu";

export async function generateMetadata() {
  const t = await getTranslations("ops.audit");
  return { title: t("recordTitle") };
}

const TENANT = /^t-[a-z0-9-]{3,60}$/;

/** One tenant asset audit record for platform operators, read-only (010 T085). */
export default async function OpsAuditRecordPage({
  params,
}: {
  params: Promise<{ tenantId: string; recordId: string }>;
}) {
  const session = await readSession();
  if (!session?.platformOps || session.demo) return null;

  const { tenantId, recordId } = await params;
  const validTenant = TENANT.test(tenantId);
  const [t, tAudit] = await Promise.all([getTranslations("ops.audit"), getTranslations("audit")]);
  const record = validTenant ? await getOperatorAuditRecord(tenantId, recordId) : null;

  return (
    <PageContainer size="lg">
      <div className="pt-3">
        <Link
          href={validTenant ? opsAuditHref(tenantId) : OPS_AUDIT_HREF}
          className="-ml-2 inline-flex min-h-11 items-center gap-1 rounded-sm px-2 text-body text-brand-foreground outline-hidden focus-ring hover:underline"
        >
          <ArrowLeft aria-hidden strokeWidth={1.5} className="size-4" />
          {t("back")}
        </Link>
      </div>
      <PageHeader
        title={t("recordTitle")}
        description={validTenant ? t("currentTenant", { tenant: tenantId }) : undefined}
        className="pt-1 md:pt-1"
      />
      <div className="flex flex-col gap-4">
        <MessageBar intent="info">{t("readOnly")}</MessageBar>
        {record?.ok ? (
          <RecordDetail
            record={record.data}
            verifyAction={verifyOperatorAuditChain.bind(null, tenantId)}
            exportAction={exportOperatorAudit.bind(null, tenantId)}
          />
        ) : (
          <ErrorState
            title={!record || record.error.code === "NOT_FOUND" ? tAudit("notFound") : tAudit("loadError")}
            className="rounded-lg border border-neutral-stroke2 bg-card"
          />
        )}
      </div>
    </PageContainer>
  );
}
