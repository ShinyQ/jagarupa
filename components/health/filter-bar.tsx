"use client";

import {
  type FormEvent,
  type ReactNode,
  useId,
  useState,
  useTransition,
} from "react";

import { useRouter } from "next/navigation";

import { ChevronDown, SlidersHorizontal } from "lucide-react";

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
  HEALTH_DEFAULT_DAYS,
  HEALTH_MAX_DAYS,
  HEALTH_PERIOD_PRESETS,
} from "@/lib/types/health";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const FIELD =
  "min-h-11 w-full rounded-md border border-neutral-stroke1 bg-card px-3 text-body text-neutral-fg1 outline-hidden focus-ring hover:border-border-strong disabled:opacity-60";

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
  const brandHint = brands && filters.brandId ? t("health.filters.onlyBrand") : null;

  return (
    <div aria-busy={pending || undefined} className="flex flex-col gap-2">
      <div className="scrollbar-none -mx-4 flex items-center gap-2 overflow-x-auto px-4 py-0.5 sm:mx-0 sm:flex-wrap sm:overflow-visible sm:px-0">
        <span
          aria-hidden
          className="flex size-11 shrink-0 items-center justify-center rounded-full bg-neutral-bg3 text-neutral-fg2"
        >
          <SlidersHorizontal strokeWidth={ICON_STROKE} className="size-[18px]" />
        </span>
        <ChipSelect
          id={`${ids}-period`}
          label={t("health.filters.period")}
          active={custom || period !== HEALTH_DEFAULT_DAYS}
          value={custom ? "custom" : String(period)}
          disabled={pending}
          onChange={onPeriod}
        >
          {HEALTH_PERIOD_PRESETS.map((days) => (
            <option key={days} value={days}>
              {t("health.filters.lastDays", { days })}
            </option>
          ))}
          <option value="custom">{t("health.filters.custom")}</option>
        </ChipSelect>

        {brands ? (
          <ChipSelect
            id={`${ids}-brand`}
            label={t("health.filters.brand")}
            active={!!filters.brandId}
            value={filters.brandId ?? ""}
            disabled={pending}
            describedBy={brandHint ? `${ids}-brand-hint` : undefined}
            onChange={(value) => setFilter("brandId", value)}
          >
            <option value="">{t("health.filters.allBrands")}</option>
            {brands.map((option) => (
              <option key={option.id} value={option.id}>
                {optionLabel(option, option.id)}
                {option.archived ? ` (${t("health.filters.archived")})` : ""}
              </option>
            ))}
          </ChipSelect>
        ) : null}

        {channels ? (
          <ChipSelect
            id={`${ids}-channel`}
            label={t("health.filters.channel")}
            active={!!filters.channelId}
            value={filters.channelId ?? ""}
            disabled={pending}
            onChange={(value) => setFilter("channelId", value)}
          >
            <option value="">{t("health.filters.allChannels")}</option>
            {channels.map((option) => (
              <option key={option.id} value={option.id}>
                {optionLabel(option, option.id)}
              </option>
            ))}
          </ChipSelect>
        ) : null}

        {plans ? (
          <ChipSelect
            id={`${ids}-plan`}
            label={t("ops.filters.plan")}
            active={!!filters.plan}
            value={filters.plan ?? ""}
            disabled={pending}
            onChange={(value) => setFilter("plan", value)}
          >
            <option value="">{t("ops.filters.allPlans")}</option>
            {plans.map((plan) => (
              <option key={plan.id} value={plan.id}>
                {plan.label}
              </option>
            ))}
          </ChipSelect>
        ) : null}

        {engines ? (
          <ChipSelect
            id={`${ids}-engine`}
            label={t("health.filters.engine")}
            active={!!filters.engineId}
            value={filters.engineId ?? ""}
            disabled={pending}
            onChange={(value) => setFilter("engineId", value)}
          >
            <option value="">{t("health.filters.allEngines")}</option>
            {engines.map((option) => (
              <option key={option.id} value={option.id}>
                {optionLabel(option, option.id)}
                {option.preview ? ` (${t("health.preview")})` : ""}
              </option>
            ))}
          </ChipSelect>
        ) : null}
      </div>

      {brandHint ? (
        <p id={`${ids}-brand-hint`} className="text-caption text-neutral-fg3">
          {brandHint}
        </p>
      ) : null}

      {custom ? (
        <form
          onSubmit={applyRange}
          className="grid grid-cols-1 items-end gap-3 rounded-lg bg-neutral-bg3 p-3 sm:grid-cols-[1fr_1fr_auto] sm:p-4"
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
          <Button type="submit" variant="primary" disabled={pending}>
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

/**
 * One filter as a pill chip: a native select (keyboard, screen reader and
 * mobile picker for free) with a visually hidden label. A chip that narrows
 * the view gets the clay tint.
 */
function ChipSelect({
  id,
  label,
  active,
  value,
  disabled,
  describedBy,
  onChange,
  children,
}: {
  id: string;
  label: string;
  active: boolean;
  value: string;
  disabled?: boolean;
  describedBy?: string;
  onChange: (value: string) => void;
  children: ReactNode;
}) {
  return (
    <div className="relative shrink-0">
      <label htmlFor={id} className="sr-only">
        {label}
      </label>
      <select
        id={id}
        title={label}
        value={value}
        disabled={disabled}
        aria-describedby={describedBy}
        onChange={(e) => onChange(e.target.value)}
        className={cn(
          "h-11 max-w-64 cursor-pointer appearance-none truncate rounded-full border pr-9 pl-4 text-body outline-hidden focus-ring transition-colors duration-150 ease-jr disabled:cursor-not-allowed disabled:opacity-60 motion-reduce:transition-none",
          active
            ? "border-transparent bg-brand-subtle font-semibold text-brand-subtle-foreground"
            : "border-neutral-stroke2 bg-card text-neutral-fg1 hover:bg-subtle-hover",
        )}
      >
        {children}
      </select>
      <ChevronDown
        aria-hidden
        strokeWidth={ICON_STROKE}
        className={cn(
          "pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2",
          active ? "text-brand-subtle-foreground" : "text-neutral-fg3",
        )}
      />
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
