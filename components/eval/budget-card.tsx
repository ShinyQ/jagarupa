"use client";

import { useTranslations } from "next-intl";

import { Card } from "@/components/ui/card";
import { ProgressBar } from "@/components/ui/progress-bar";
import type { EvalBudget } from "@/lib/types/eval";

import { num } from "./eval-format";
import { useAppLocale } from "./use-app-locale";

type Consumed = { imageCalls: number; usd: number; durationS: number };

/** Budget caps of an eval (FR-008), optionally with the consumed share. */
export function BudgetCard({
  budget,
  consumed,
  className,
}: {
  budget: EvalBudget;
  consumed?: Consumed | null;
  className?: string;
}) {
  const t = useTranslations("eval");
  const locale = useAppLocale();
  const rows: Array<{ key: string; label: string; max: string; used: string | null; value: number; cap: number }> = [
    {
      key: "images",
      label: t("budget.imageCalls"),
      max: num(budget.maxImageCalls, locale, 0) ?? "",
      used: consumed ? num(consumed.imageCalls, locale, 0) : null,
      value: consumed?.imageCalls ?? 0,
      cap: budget.maxImageCalls,
    },
    {
      key: "usd",
      label: t("budget.usd"),
      max: t("common.usd", { value: num(budget.maxUsd, locale, 2) ?? "" }),
      used: consumed ? t("common.usd", { value: num(consumed.usd, locale, 2) ?? "" }) : null,
      value: consumed?.usd ?? 0,
      cap: budget.maxUsd,
    },
    {
      key: "duration",
      label: t("budget.duration"),
      max: t("common.minutes", { value: num(budget.maxDurationS / 60, locale, 0) ?? "" }),
      used: consumed
        ? t("common.minutes", { value: num(consumed.durationS / 60, locale, 0) ?? "" })
        : null,
      value: consumed?.durationS ?? 0,
      cap: budget.maxDurationS,
    },
  ];

  return (
    <Card className={className}>
      <div className="p-4">
        <h2 className="text-subtitle font-semibold text-neutral-fg1">
          {t("budget.title")}
        </h2>
        <dl className="mt-3 flex flex-col gap-3">
          {rows.map((row) => (
            <div key={row.key} className="flex flex-col gap-1">
              <div className="flex items-baseline justify-between gap-3">
                <dt className="text-body text-neutral-fg2">{row.label}</dt>
                <dd className="metric text-body font-semibold text-neutral-fg1">
                  {row.used !== null
                    ? t("budget.consumed", { used: row.used, max: row.max })
                    : row.max}
                </dd>
              </div>
              {row.used !== null ? (
                <ProgressBar
                  value={row.value}
                  max={row.cap > 0 ? row.cap : 1}
                  variant={row.cap > 0 && row.value / row.cap >= 0.9 ? "warning" : "default"}
                  aria-label={row.label}
                />
              ) : null}
            </div>
          ))}
        </dl>
        <p className="mt-3 text-caption text-neutral-fg3">{t("budget.hint")}</p>
      </div>
    </Card>
  );
}
