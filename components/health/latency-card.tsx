import { useTranslations } from "next-intl";

import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import { formatSeconds } from "@/lib/health/format";
import { HEALTH_SMALL_N, type LatencySection } from "@/lib/types/health";

import { BreakdownList, InfoCard } from "./info-card";
import { SmallNHint } from "./small-n-hint";

/** End-to-end run latency p50 and p95 and queue wait p50 (FR-028). */
export function LatencyCard({ latency }: { latency: LatencySection }) {
  const { locale } = useHealthLabels();
  const t = useTranslations("health.latency");
  return (
    <InfoCard
      title={t("title")}
      value={formatSeconds(latency.p50Ms, locale)}
      caption={
        <div className="flex flex-col gap-1">
          <span>{t("caption", { n: latency.n })}</span>
          {latency.n < HEALTH_SMALL_N ? <SmallNHint n={latency.n} /> : null}
        </div>
      }
    >
      <BreakdownList
        rows={[
          { key: "p50", label: t("p50"), value: formatSeconds(latency.p50Ms, locale) },
          { key: "p95", label: t("p95"), value: formatSeconds(latency.p95Ms, locale) },
          {
            key: "queue",
            label: t("queueP50"),
            value: formatSeconds(latency.queueP50Ms, locale),
          },
        ]}
      />
    </InfoCard>
  );
}
