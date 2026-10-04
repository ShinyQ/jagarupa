import { getTranslations } from "next-intl/server";

import { RecordDetail } from "@/components/audit/record-detail";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ErrorState } from "@/components/ui/error-state";
import { getAuditRecord } from "@/lib/actions/audit/audit.actions";
import { AUDIT_HREF } from "@/lib/nav/seller-menu";

export async function generateMetadata() {
  const t = await getTranslations("audit");
  return { title: t("recordTitle") };
}

/** One asset audit record with its decision history and exports (010 US3, T052). */
export default async function AuditRecordPage({
  params,
}: {
  params: Promise<{ recordId: string }>;
}) {
  const { recordId } = await params;
  const t = await getTranslations("audit");
  const record = await getAuditRecord(recordId);

  return (
    <PageContainer className="pb-24 md:pb-6">
      <PageHeader
        back={{ href: AUDIT_HREF, label: t("back") }}
        title={t("recordTitle")}
      />
      {record.ok ? (
        <RecordDetail record={record.data} />
      ) : (
        <ErrorState
          title={
            record.error.code === "NOT_FOUND" ? t("notFound") : t("loadError")
          }
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      )}
    </PageContainer>
  );
}
