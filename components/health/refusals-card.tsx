import { useTranslations } from "next-intl";

import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import { formatCount, formatPercent } from "@/lib/health/format";
import { HEALTH_SMALL_N, type RefusalsSection } from "@/lib/types/health";

import { BreakdownList, InfoCard } from "./info-card";
import { SmallNHint } from "./small-n-hint";

/** Refused briefs by input gate and pre-check, with the top refusal rules (FR-017). */
export function RefusalsCard({ refusals }: { refusals: RefusalsSection }) {
  const { locale, ruleTitle } = useHealthLabels();
  const t = useTranslations("health.refusals");
  return (
    <InfoCard
      title={t("title")}
      value={formatCount(refusals.count, locale)}
      caption={
        <div className="flex flex-col gap-1">
          <span>
            {t("rate", {
              rate: formatPercent(refusals.rate, locale, 1),
              n: refusals.n,
            })}
          </span>
          {refusals.n < HEALTH_SMALL_N ? <SmallNHint n={refusals.n} /> : null}
        </div>
      }
    >
      <BreakdownList
        rows={[
          {
            key: "inputGate",
            label: t("inputGate"),
            value: formatCount(refusals.inputGate, locale),
          },
          {
            key: "precheck",
            label: t("precheck"),
            value: formatCount(refusals.precheck, locale),
          },
          ...refusals.topRules.slice(0, 3).map((rule) => ({
            key: `rule-${rule.key}`,
            label: (
              <span className="flex min-w-0 flex-col">
                <span className="truncate">{ruleTitle(rule.key)}</span>
                <span className="font-mono text-neutral-fg3">{rule.key}</span>
              </span>
            ),
            value: formatCount(rule.count, locale),
          })),
        ]}
      />
    </InfoCard>
  );
}
