"use client";

import { useTranslations } from "next-intl";

import { ChartDonut } from "@/components/charts/lazy";
import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import { formatCount, formatPercent } from "@/lib/health/format";
import type { SlopBands as SlopBandsData } from "@/lib/types/health";

/**
 * Theme tokens in row order, never hardcoded colors: good is teal, the
 * middle band amber, below 60 crimson (never clay for "bad").
 */
const BAND_COLORS = [
  "hsl(var(--chart-2))",
  "hsl(var(--chart-4))",
  "hsl(var(--status-danger-strong))",
];

/** Share of final verdicts per slop band: below 60, 60 to 74, 75 and above (FR-015). */
export function SlopBands({ bands }: { bands: SlopBandsData }) {
  const { locale } = useHealthLabels();
  const t = useTranslations("health.slopBands");
  const total = bands.below60 + bands.band60to74 + bands.pass75;
  const rows = [
    { key: "pass75", name: t("pass75"), value: bands.pass75 },
    { key: "band60to74", name: t("band60to74"), value: bands.band60to74 },
    { key: "below60", name: t("below60"), value: bands.below60 },
  ];

  if (total === 0) {
    return <p className="text-body text-neutral-fg3">{t("empty")}</p>;
  }

  return (
    <div className="grid min-w-0 items-center gap-4 sm:grid-cols-[minmax(0,220px)_1fr]">
      <ChartDonut
        data={rows.map(({ name, value }) => ({ name, value }))}
        colors={BAND_COLORS}
        height={200}
        caption={t("caption")}
        centerValue={formatCount(total, locale)}
        centerLabel={t("verdicts")}
        valueFormat={(n) => formatCount(n, locale)}
      />
      <ul className="flex flex-col gap-2">
        {rows.map((row, i) => (
          <li
            key={row.key}
            className="flex items-baseline justify-between gap-3 border-b border-neutral-stroke2 pb-2 last:border-b-0"
          >
            <span className="flex items-center gap-2 text-body text-neutral-fg2">
              <span
                aria-hidden
                className="size-3 shrink-0 rounded-full"
                style={{ backgroundColor: BAND_COLORS[i] }}
              />
              {row.name}
            </span>
            <span className="font-display text-subtitle font-bold text-neutral-fg1 tabular-nums">
              {formatCount(row.value, locale)}
              <span className="ml-2 text-caption font-normal text-neutral-fg3">
                {formatPercent(row.value / total, locale)}
              </span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
