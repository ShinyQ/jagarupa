import { useTranslations } from "next-intl";

import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import { formatCount } from "@/lib/health/format";
import type { SafetySection } from "@/lib/types/health";

import { BreakdownList, InfoCard } from "./info-card";

/** Safety events by source and severity, deduplicated per run and subject (FR-018). */
export function SafetyCard({ safety }: { safety: SafetySection }) {
  const { locale, keyLabel } = useHealthLabels();
  const t = useTranslations("health.safety");
  return (
    <InfoCard
      title={t("title")}
      value={formatCount(safety.total, locale)}
      tone={safety.total > 0 ? "danger" : "neutral"}
      caption={safety.total === 0 ? t("none") : t("caption")}
    >
      <BreakdownList
        rows={[
          ...safety.bySource.map((row) => ({
            key: `source-${row.key}`,
            label: keyLabel(`health.safety.source.${row.key}`),
            value: formatCount(row.count, locale),
          })),
          ...safety.bySeverity.map((row) => ({
            key: `severity-${row.key}`,
            // Content Safety reports numeric levels (0 to 7); Guardian uses rule severities.
            label: /^\d+$/.test(row.key)
              ? t("severityLevel", { level: row.key })
              : keyLabel(`health.safety.severity.${row.key}`),
            value: formatCount(row.count, locale),
          })),
        ]}
      />
    </InfoCard>
  );
}
