import Link from "next/link";

import { useTranslations } from "next-intl";

import { formatCount } from "@/lib/health/format";
import {
  type HealthHrefInput,
  safetyEventsHref,
} from "@/lib/health/query-params";
import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import { HEALTH_SAFETY_HREF } from "@/lib/nav/health-menu";
import type { SafetyEventFilters, SafetySection } from "@/lib/types/health";

import { BreakdownList, InfoCard } from "./info-card";

const LINK =
  "inline-flex min-h-11 items-center rounded-sm text-brand-foreground outline-hidden focus-ring hover:underline";

/**
 * Safety events by source and severity, deduplicated per run and subject
 * (FR-018). With a `view`, each row opens the events list of that source or
 * severity for the same period and filters.
 */
export function SafetyCard({
  safety,
  view,
}: {
  safety: SafetySection;
  view?: HealthHrefInput;
}) {
  const { locale, keyLabel } = useHealthLabels();
  const t = useTranslations("health.safety");

  function linked(label: string, filter: Partial<SafetyEventFilters>) {
    if (!view) return label;
    return (
      <Link
        href={safetyEventsHref(HEALTH_SAFETY_HREF, view, filter)}
        className={LINK}
        aria-label={t("openEvents", { label })}
      >
        {label}
      </Link>
    );
  }

  const severityLabel = (key: string) =>
    // Content Safety reports numeric levels (0 to 7); Guardian uses rule severities.
    /^\d+$/.test(key)
      ? t("severityLevel", { level: key })
      : keyLabel(`health.safety.severity.${key}`);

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
            label: linked(keyLabel(`health.safety.source.${row.key}`), {
              source: row.key as SafetyEventFilters["source"],
            }),
            value: formatCount(row.count, locale),
          })),
          ...safety.bySeverity.map((row) => ({
            key: `severity-${row.key}`,
            label: linked(severityLabel(row.key), { severity: row.key }),
            value: formatCount(row.count, locale),
          })),
        ]}
      />
      {view && safety.total > 0 ? (
        <Link
          href={safetyEventsHref(HEALTH_SAFETY_HREF, view, {})}
          className={`${LINK} text-caption`}
        >
          {t("viewAll")}
        </Link>
      ) : null}
    </InfoCard>
  );
}
