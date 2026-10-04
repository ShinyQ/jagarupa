"use client";

import { useId } from "react";

import Link from "next/link";
import { useRouter } from "next/navigation";

import { ArrowRight, Search } from "lucide-react";
import { useTranslations } from "next-intl";

import {
  type FilterOption,
  FilterSelect,
} from "@/components/ui/filter-dropdown";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import {
  activeCampaignFilterCount,
  type CampaignFilterOptions,
  campaignsHref,
  type CampaignFilters as Filters,
} from "@/lib/campaign-library/filters";

const PERIODS = [7, 30, 90] as const;
const DAY_MS = 86_400_000;
const PILL_WIDTH = "[&_select]:max-w-48";

function isoDaysAgo(days: number): string {
  const date = new Date(Date.now() - days * DAY_MS);
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

/**
 * Which period preset the URL dates match. A day of slack keeps the server
 * and the browser (different time zones) on the same answer.
 */
function currentPeriod(filters: Filters): string {
  if (!filters.from && !filters.to) return "all";
  if (filters.to) return "custom";
  const from = Date.parse(`${filters.from}T00:00:00Z`);
  if (Number.isNaN(from)) return "custom";
  const days = Math.round((Date.now() - from) / DAY_MS);
  const match = PERIODS.find((preset) => Math.abs(days - preset) <= 1);
  return match ? String(match) : "custom";
}

export function clearedFilters(filters: Filters): Filters {
  return { ...filters, channel: "", occasion: "", sku: "", from: "", to: "" };
}

/**
 * Search plus filter pills (FR-036): channel, occasion, product and approval
 * period apply as soon as they change. Filters live in the URL, so the page
 * renders on the server.
 */
export function CampaignFilters({
  filters,
  options,
}: {
  filters: Filters;
  options: CampaignFilterOptions;
}) {
  const t = useTranslations("campaignLibrary.filters");
  const router = useRouter();
  const ids = useId();
  const active = activeCampaignFilterCount(filters);
  const period = currentPeriod(filters);

  function apply(next: Filters) {
    router.push(campaignsHref(next));
  }

  const withAny = (
    label: string,
    items: Array<{ id: string; label: string }>,
  ) =>
    [
      { value: "", label },
      ...items.map((item) => ({ value: item.id, label: item.label })),
    ] satisfies FilterOption[];

  const periodOptions: FilterOption[] = [
    { value: "all", label: t("period.all") },
    ...PERIODS.map((days) => ({
      value: String(days),
      label: t("period.last", { days }),
    })),
    ...(period === "custom"
      ? [
          {
            value: "custom",
            label: filters.to
              ? t("period.range", {
                  from: filters.from || "...",
                  to: filters.to,
                })
              : t("period.since", { from: filters.from }),
          },
        ]
      : []),
  ];

  return (
    <div className="flex flex-col gap-2 lg:flex-row lg:items-center">
      <form
        role="search"
        className="relative min-w-0 flex-1 lg:min-w-64"
        onSubmit={(e) => {
          e.preventDefault();
          const q = String(new FormData(e.currentTarget).get("q") ?? "")
            .trim()
            .slice(0, 100);
          apply({ ...filters, q });
        }}
      >
        <label htmlFor={`${ids}-q`} className="sr-only">
          {t("searchLabel")}
        </label>
        <Search
          aria-hidden
          strokeWidth={ICON_STROKE}
          className="pointer-events-none absolute top-1/2 left-3.5 size-[18px] -translate-y-1/2 text-neutral-fg3"
        />
        <input
          id={`${ids}-q`}
          name="q"
          type="search"
          defaultValue={filters.q}
          maxLength={100}
          placeholder={t("searchPlaceholder")}
          className="h-11 w-full min-w-0 rounded-full border border-neutral-stroke2 bg-card pr-12 pl-10 text-body text-neutral-fg1 outline-hidden focus-ring placeholder:text-neutral-fg3 hover:border-border-strong [&::-webkit-search-cancel-button]:hidden"
        />
        <button
          type="submit"
          aria-label={t("searchSubmit")}
          title={t("searchSubmit")}
          className="group/submit absolute inset-y-0 right-0 flex w-11 items-center justify-center rounded-full outline-hidden focus-ring"
        >
          <span className="flex size-8 items-center justify-center rounded-full bg-neutral-bg3 text-neutral-fg1 transition-colors duration-150 ease-jr group-hover/submit:bg-clay-500 group-hover/submit:text-white motion-reduce:transition-none">
            <ArrowRight
              aria-hidden
              strokeWidth={ICON_STROKE}
              className="size-4"
            />
          </span>
        </button>
      </form>

      <div className="-mx-4 scrollbar-none flex items-center gap-2 overflow-x-auto px-4 lg:mx-0 lg:overflow-visible lg:px-0">
        <FilterSelect
          label={t("channel")}
          value={filters.channel}
          allValue=""
          options={withAny(t("anyChannel"), options.channels)}
          onChange={(channel) => apply({ ...filters, channel })}
          className={PILL_WIDTH}
        />
        <FilterSelect
          label={t("occasion")}
          value={filters.occasion}
          allValue=""
          options={withAny(
            t("anyOccasion"),
            options.occasions.filter((o) => o.id !== "none"),
          )}
          onChange={(occasion) => apply({ ...filters, occasion })}
          className={PILL_WIDTH}
        />
        {options.products.length > 0 ? (
          <FilterSelect
            label={t("product")}
            value={filters.sku}
            allValue=""
            options={withAny(t("anyProduct"), options.products)}
            onChange={(sku) => apply({ ...filters, sku })}
            className={PILL_WIDTH}
          />
        ) : null}
        <FilterSelect
          label={t("period.label")}
          value={period}
          allValue="all"
          options={periodOptions}
          onChange={(value) => {
            if (value === "custom") return;
            apply({
              ...filters,
              from: value === "all" ? "" : isoDaysAgo(Number(value)),
              to: "",
            });
          }}
        />
        {active > 0 ? (
          <Link
            href={campaignsHref(clearedFilters(filters))}
            className="inline-flex min-h-11 shrink-0 items-center rounded-md px-2 text-body font-semibold whitespace-nowrap text-brand-foreground outline-hidden focus-ring hover:underline"
          >
            {t("clear")}
          </Link>
        ) : null}
      </div>
    </div>
  );
}
