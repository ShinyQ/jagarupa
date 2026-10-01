import { useTranslations } from "next-intl";

import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import { formatCount, formatPercent } from "@/lib/health/format";
import { type FidelitySection, HEALTH_SMALL_N } from "@/lib/types/health";

import { InfoCard } from "./info-card";
import { SmallNHint } from "./small-n-hint";

/** Product fidelity pass rate over generated final subjects (FR-016). */
export function FidelityCard({ fidelity }: { fidelity: FidelitySection }) {
  const { locale } = useHealthLabels();
  const t = useTranslations("health.fidelity");
  return (
    <InfoCard
      title={t("title")}
      value={formatPercent(fidelity.rate, locale)}
      caption={
        <div className="flex flex-col gap-1">
          <span>{t("n", { n: fidelity.n })}</span>
          {fidelity.n < HEALTH_SMALL_N ? <SmallNHint n={fidelity.n} /> : null}
          {fidelity.excludedNonGenerated > 0 ? (
            <span>
              {t("excluded", {
                count: formatCount(fidelity.excludedNonGenerated, locale),
              })}
            </span>
          ) : null}
        </div>
      }
    />
  );
}
