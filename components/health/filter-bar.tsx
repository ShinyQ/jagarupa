"use client";

import {
  type FormEvent,
  type ReactNode,
  useId,
  useState,
  useTransition,
} from "react";

import { useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import {
  type HealthHrefInput,
  healthViewHref,
  isValidRange,
  jakartaToday,
  type PeriodChoice,
} from "@/lib/health/query-params";
import {
  type FilterOption,
  HEALTH_MAX_DAYS,
  HEALTH_PERIOD_PRESETS,
} from "@/lib/types/health";
import { cn } from "@/lib/utils";

const FIELD =
  "min-h-11 w-full rounded-sm border border-neutral-stroke1 bg-card px-3 text-body text-neutral-fg1 outline-hidden focus-ring hover:border-border-strong disabled:opacity-60";

type Filters = {
  from: string;
  to: string;
  brandId?: string | null;
  channelId?: string | null;
  engineId?: string | null;
  plan?: string | null;
};

/**
 * Health filters (FR-008, FR-009): period presets or a custom range up to 90
 * days, then brand, channel and engine for sellers, or plan and engine for
 * operators. Every change writes the page address and resets paging.
 */
export function FilterBar({
  pathname,
  period,
  filters,
  brands,
  channels,
  engines,
  plans,
  sort,
  extraQuery,
}: {
  pathname: string;
  period: PeriodChoice;
  filters: Filters;
  brands?: FilterOption[];
  channels?: FilterOption[];
  engines?: FilterOption[];
  plans?: { id: string; label: string }[];
  sort?: string;
  /** Extra page address params kept across filter changes (for example the safety source). */
  extraQuery?: string;
}) {
  const { t, optionLabel } = useHealthLabels();
  const router = useRouter();
  const ids = useId();
  const [pending, startTransition] = useTransition();
  const [custom, setCustom] = useState(period === "custom");
  const [range, setRange] = useState({ from: filters.from, to: filters.to });
  const [rangeError, setRangeError] = useState(false);

  function go(next: Partial<HealthHrefInput>) {
    const href = healthViewHref(pathname, {
      period,
      filters,
      sort,
      ...next,
      page: 1,
    });
    const full = extraQuery
      ? `${href}${href.includes("?") ? "&" : "?"}${extraQuery}`
      : href;
    startTransition(() => router.push(full, { scroll: false }));
  }

  function setFilter(key: keyof Filters, value: string) {
    go({ filters: { ...filters, [key]: value || null } });
  }

  function onPeriod(value: string) {
    if (value === "custom") {
      setCustom(true);
      return;
    }
    setCustom(false);
    go({ period: Number(value) as PeriodChoice });
  }

  function applyRange(event: FormEvent) {
    event.preventDefault();
    if (!isValidRange(range.from, range.to)) {
      setRangeError(true);
      return;
    }
    setRangeError(false);
    go({ period: "custom", filters: { ...filters, ...range } });
  }

  const today = jakartaToday();

  return (
    <div
      aria-busy={pending || undefined}
      className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-3 sm:p-4"
    >
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Field id={`${ids}-period`} label={t("health.filters.period")}>
          <select
            id={`${ids}-period`}
            className={FIELD}
            value={custom ? "custom" : String(period)}
            disabled={pending}
            onChange={(e) => onPeriod(e.target.value)}
          >
            {HEALTH_PERIOD_PRESETS.map((days) => (
              <option key={days} value={days}>
                {t("health.filters.lastDays", { days })}
              </option>
            ))}
            <option value="custom">{t("health.filters.custom")}</option>
          </select>
        </Field>

        {brands ? (
          <Field
            id={`${ids}-brand`}
            label={t("health.filters.brand")}
            hint={filters.brandId ? t("health.filters.onlyBrand") : undefined}
          >
            <select
              id={`${ids}-brand`}
              className={FIELD}
              value={filters.brandId ?? ""}
              disabled={pending}
              onChange={(e) => setFilter("brandId", e.target.value)}
            >
              <option value="">{t("health.filters.allBrands")}</option>
              {brands.map((option) => (
                <option key={option.id} value={option.id}>
                  {optionLabel(option, option.id)}
                  {option.archived ? ` (${t("health.filters.archived")})` : ""}
                </option>
              ))}
            </select>
          </Field>
        ) : null}

        {channels ? (
          <Field id={`${ids}-channel`} label={t("health.filters.channel")}>
            <select
              id={`${ids}-channel`}
              className={FIELD}
              value={filters.channelId ?? ""}
              disabled={pending}
              onChange={(e) => setFilter("channelId", e.target.value)}
            >
              <option value="">{t("health.filters.allChannels")}</option>
              {channels.map((option) => (
                <option key={option.id} value={option.id}>
                  {optionLabel(option, option.id)}
                </option>
              ))}
            </select>
          </Field>
        ) : null}

        {plans ? (
          <Field id={`${ids}-plan`} label={t("ops.filters.plan")}>
            <select
              id={`${ids}-plan`}
              className={FIELD}
              value={filters.plan ?? ""}
              disabled={pending}
              onChange={(e) => setFilter("plan", e.target.value)}
            >
              <option value="">{t("ops.filters.allPlans")}</option>
              {plans.map((plan) => (
                <option key={plan.id} value={plan.id}>
                  {plan.label}
                </option>
              ))}
            </select>
          </Field>
        ) : null}

        {engines ? (
          <Field id={`${ids}-engine`} label={t("health.filters.engine")}>
            <select
              id={`${ids}-engine`}
              className={FIELD}
              value={filters.engineId ?? ""}
              disabled={pending}
              onChange={(e) => setFilter("engineId", e.target.value)}
            >
              <option value="">{t("health.filters.allEngines")}</option>
              {engines.map((option) => (
                <option key={option.id} value={option.id}>
                  {optionLabel(option, option.id)}
                  {option.preview ? ` (${t("health.preview")})` : ""}
                </option>
              ))}
            </select>
          </Field>
        ) : null}
      </div>

      {custom ? (
        <form
          onSubmit={applyRange}
          className="grid grid-cols-1 items-end gap-3 sm:grid-cols-[1fr_1fr_auto]"
        >
          <Field id={`${ids}-from`} label={t("health.filters.from")}>
            <input
              id={`${ids}-from`}
              type="date"
              className={FIELD}
              value={range.from}
              max={today}
              aria-invalid={rangeError || undefined}
              onChange={(e) => setRange((r) => ({ ...r, from: e.target.value }))}
            />
          </Field>
          <Field id={`${ids}-to`} label={t("health.filters.to")}>
            <input
              id={`${ids}-to`}
              type="date"
              className={FIELD}
              value={range.to}
              max={today}
              aria-invalid={rangeError || undefined}
              onChange={(e) => setRange((r) => ({ ...r, to: e.target.value }))}
            />
          </Field>
          <Button
            type="submit"
            variant="primary"
            className="min-h-11"
            disabled={pending}
          >
            {t("health.filters.apply")}
          </Button>
          {rangeError ? (
            <p
              role="alert"
              className="text-caption text-status-danger-fg sm:col-span-3"
            >
              {t("health.filters.rangeInvalid", { maxDays: HEALTH_MAX_DAYS })}
            </p>
          ) : null}
        </form>
      ) : null}
    </div>
  );
}

function Field({
  id,
  label,
  hint,
  children,
  className,
}: {
  id: string;
  label: string;
  hint?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex min-w-0 flex-col gap-1", className)}>
      <label htmlFor={id} className="text-caption font-semibold text-neutral-fg2">
        {label}
      </label>
      {children}
      {hint ? <p className="text-caption text-neutral-fg3">{hint}</p> : null}
    </div>
  );
}
