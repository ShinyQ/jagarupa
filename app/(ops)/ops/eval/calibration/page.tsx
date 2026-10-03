import { Ruler } from "lucide-react";
import { getTranslations } from "next-intl/server";

import { CalibrationBuilder } from "@/components/eval/calibration-builder";
import { PageContainer } from "@/components/layout/page-container";
import { OpsPageHeader } from "@/components/ops/ops-page-header";
import { MessageBar } from "@/components/ui/message-bar";
import { listCalibrationSets } from "@/lib/actions/ops-eval/calibration";
import { localizeError } from "@/lib/i18n/error-message";

export async function generateMetadata() {
  const t = await getTranslations("eval.calibration");
  return { title: t("title"), robots: { index: false } };
}

/** Calibration set builder (US7). */
export default async function CalibrationPage() {
  const t = await getTranslations("eval.calibration");
  const te = await getTranslations("errors");
  const sets = await listCalibrationSets();
  return (
    <PageContainer size="full">
      <OpsPageHeader
        title={t("title")}
        description={t("description")}
        icon={<Ruler />}
      />
      {sets.ok ? (
        <CalibrationBuilder sets={sets.data} />
      ) : (
        <MessageBar intent="error">{localizeError(te, sets.error)}</MessageBar>
      )}
    </PageContainer>
  );
}
