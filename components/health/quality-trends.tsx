"use client";

import { useTranslations } from "next-intl";

import { ChartLine } from "@/components/charts/lazy";
import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import { formatDecimal, formatPercent } from "@/lib/health/format";
import type { AppLocale } from "@/lib/i18n/locale";
import type { SeriesPoint } from "@/lib/types/health";

/** Day label for a `YYYY-MM-DD` bucket (already an Asia/Jakarta day). */
export function dayLabel(date: string, locale: AppLocale): string {
  const ms = Date.parse(`${date}T00:00:00Z`);
  if (Number.isNaN(ms)) return date;
  return new Intl.DateTimeFormat(locale === "id" ? "id-ID" : "en-US", {
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  }).format(ms);
}

function point(
  label: string,
  values: Record<string, number | null>,
): Record<string, string | number> {
  const out: Record<string, string | number> = { day: label };
  for (const [key, value] of Object.entries(values)) {
    if (value !== null && Number.isFinite(value)) out[key] = value;
  }
  return out;
}

/**
 * Daily compliance and score trends (FR-014, FR-015). Charts load lazily
 * (seller bundle budget) and each renders an sr-only table alternative.
 */
export function QualityTrends({ series }: { series: SeriesPoint[] }) {
  const { locale } = useHealthLabels();
  const t = useTranslations("health.trends");

  const rates = series.map((p) =>
    point(dayLabel(p.date, locale), {
      firstPass: p.firstPass,
      final: p.final,
    }),
  );
  const scores = series.map((p) =>
    point(dayLabel(p.date, locale), { rubric: p.rubric, slop: p.slop }),
  );

  if (series.length === 0) {
    return <p className="text-body text-neutral-fg3">{t("empty")}</p>;
  }

  return (
    <div className="grid min-w-0 gap-6 lg:grid-cols-2">
      <div className="min-w-0">
        <h3 className="mb-2 text-body font-semibold text-neutral-fg1">
          {t("complianceTitle")}
        </h3>
        <ChartLine
          data={rates}
          xKey="day"
          series={[
            { key: "firstPass", name: t("firstPass") },
            { key: "final", name: t("final") },
          ]}
          yDomain={[0, 1]}
          valueFormat={(n) => formatPercent(n, locale)}
          caption={t("complianceCaption")}
          height={220}
        />
      </div>
      <div className="min-w-0">
        <h3 className="mb-2 text-body font-semibold text-neutral-fg1">
          {t("scoresTitle")}
        </h3>
        <ChartLine
          data={scores}
          xKey="day"
          series={[
            { key: "rubric", name: t("rubric") },
            { key: "slop", name: t("slop") },
          ]}
          yDomain={[0, 100]}
          referenceLines={[
            { y: 60, label: t("line60") },
            { y: 75, label: t("line75") },
          ]}
          valueFormat={(n) => formatDecimal(n, locale, 0)}
          caption={t("scoresCaption")}
          height={220}
        />
      </div>
    </div>
  );
}
