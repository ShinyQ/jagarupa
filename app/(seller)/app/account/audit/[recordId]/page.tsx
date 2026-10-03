import Link from "next/link";

import { ArrowLeft } from "lucide-react";
import { getTranslations } from "next-intl/server";

import { RecordDetail } from "@/components/audit/record-detail";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ErrorState } from "@/components/ui/error-state";
import { getAuditRecord } from "@/lib/actions/audit/audit.actions";
import { AUDIT_HREF } from "@/lib/nav/seller-menu";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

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
    <PageContainer size="lg" className="pb-24 md:pb-6">
      <div className="pt-3">
        <Link
          href={AUDIT_HREF}
          className="-ml-2 inline-flex min-h-11 items-center gap-1.5 rounded-md px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover motion-reduce:transition-none"
        >
          <ArrowLeft aria-hidden strokeWidth={ICON_STROKE} className="size-[18px]" />
          {t("back")}
        </Link>
      </div>
      <PageHeader title={t("recordTitle")} className="pt-1 md:pt-1" />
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
