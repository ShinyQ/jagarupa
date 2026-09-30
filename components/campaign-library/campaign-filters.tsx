"use client";

import { useId, useState } from "react";

import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { SlidersHorizontal } from "lucide-react";

import { Button, buttonVariants } from "@/components/ui/button";
import {
  activeCampaignFilterCount,
  type CampaignFilterOptions,
  type CampaignFilters as Filters,
  campaignsHref,
} from "@/lib/campaign-library/filters";
import { cn } from "@/lib/utils";

const FIELD =
  "min-h-11 w-full rounded-sm border border-neutral-stroke1 bg-card px-3 text-body text-neutral-fg1 outline-hidden focus-ring hover:border-border-strong";

const FilterDrawer = dynamic(() => import("./campaign-filter-drawer"), { ssr: false });

export function clearedFilters(filters: Filters): Filters {
  return { ...filters, channel: "", occasion: "", sku: "", from: "", to: "" };
}

export function datesInvalid(filters: Filters): boolean {
  return !!filters.from && !!filters.to && filters.to < filters.from;
}

/** Channel, occasion, product and approval date range fields (FR-036). */
export function FilterFields({
  draft,
  onChange,
  options,
  layout,
}: {
  draft: Filters;
  onChange: (next: Filters) => void;
  options: CampaignFilterOptions;
  layout: "stack" | "row";
}) {
  const t = useTranslations("campaignLibrary.filters");
  const ids = useId();
  const select = (
    key: "channel" | "occasion" | "sku",
    label: string,
    items: CampaignFilterOptions["channels"],
  ) => (
    <div className="flex min-w-0 flex-col gap-1">
      <label htmlFor={`${ids}-${key}`} className="text-body font-semibold text-neutral-fg1">
        {label}
      </label>
      <select
        id={`${ids}-${key}`}
        className={FIELD}
        value={draft[key]}
        onChange={(e) => onChange({ ...draft, [key]: e.target.value })}
      >
        <option value="">{t("any")}</option>
        {items.map((item) => (
          <option key={item.id} value={item.id}>
            {item.label}
          </option>
        ))}
      </select>
    </div>
  );
  const date = (key: "from" | "to", label: string) => (
    <div className="flex min-w-0 flex-col gap-1">
      <label htmlFor={`${ids}-${key}`} className="text-body font-semibold text-neutral-fg1">
        {label}
      </label>
      <input
        id={`${ids}-${key}`}
        type="date"
        className={FIELD}
        value={draft[key]}
        min={key === "to" ? draft.from || undefined : undefined}
        aria-invalid={key === "to" && datesInvalid(draft) ? true : undefined}
        aria-describedby={key === "to" && datesInvalid(draft) ? `${ids}-date-error` : undefined}
        onChange={(e) => onChange({ ...draft, [key]: e.target.value })}
      />
    </div>
  );
  return (
    <div className="flex flex-col gap-2">
      <div
        className={cn(
          "grid gap-3",
          layout === "row" ? "grid-cols-5 gap-2" : "grid-cols-1 sm:grid-cols-2",
        )}
      >
        {select("channel", t("channel"), options.channels)}
        {select(
          "occasion",
          t("occasion"),
          options.occasions.filter((o) => o.id !== "none"),
        )}
        {select("sku", t("product"), options.products)}
        {date("from", t("from"))}
        {date("to", t("to"))}
      </div>
      {datesInvalid(draft) ? (
        <p id={`${ids}-date-error`} className="text-caption text-status-danger-fg">
          {t("dateError")}
        </p>
      ) : null}
    </div>
  );
}

/**
 * Search plus filters (FR-036): a filter sheet on phones, an inline filter
 * row from `md` up. Filters live in the URL, so the page renders on the server.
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
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState<Filters>(filters);
  const active = activeCampaignFilterCount(filters);

  function apply(next: Filters) {
    if (datesInvalid(next)) return;
    router.push(campaignsHref(next));
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex gap-2">
        <form
          role="search"
          className="flex min-w-0 flex-1 gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            const q = String(new FormData(e.currentTarget).get("q") ?? "").trim().slice(0, 100);
            apply({ ...filters, q });
          }}
        >
          <label htmlFor={`${ids}-q`} className="sr-only">
            {t("searchLabel")}
          </label>
          <input
            id={`${ids}-q`}
            name="q"
            type="search"
            defaultValue={filters.q}
            maxLength={100}
            placeholder={t("searchPlaceholder")}
            className="min-h-11 min-w-0 flex-1 rounded-sm border border-neutral-stroke1 bg-card px-3 text-body text-neutral-fg1 outline-hidden placeholder:text-neutral-fg3 focus-ring hover:border-border-strong"
          />
          <button
            type="submit"
            className={cn(buttonVariants({ variant: "outline", size: "lg" }), "min-h-11")}
          >
            {t("searchSubmit")}
          </button>
        </form>
        <Button
          type="button"
          variant="outline"
          className="min-h-11 md:hidden"
          onClick={() => setOpen(true)}
          aria-haspopup="dialog"
          aria-expanded={open}
        >
          <SlidersHorizontal aria-hidden />
          {t("open")}
          {active > 0 ? (
            <span className="rounded-sm bg-brand-subtle px-1.5 text-caption text-brand-subtle-foreground tabular-nums">
              {t("active", { count: active })}
            </span>
          ) : null}
        </Button>
      </div>

      <form
        aria-label={t("title")}
        className="hidden flex-col gap-2 rounded-lg border border-neutral-stroke2 bg-card p-3 md:flex"
        onSubmit={(e) => {
          e.preventDefault();
          apply(draft);
        }}
      >
        <FilterFields draft={draft} onChange={setDraft} options={options} layout="row" />
        <div className="flex items-center justify-end gap-2">
          {active > 0 ? (
            <Link
              href={campaignsHref(clearedFilters(filters))}
              className={cn(buttonVariants({ variant: "subtle" }), "min-h-11")}
            >
              {t("clear")}
            </Link>
          ) : null}
          <Button type="submit" variant="primary" className="min-h-11" disabled={datesInvalid(draft)}>
            {t("apply")}
          </Button>
        </div>
      </form>

      {open ? (
        <FilterDrawer
          filters={filters}
          options={options}
          onApply={(next) => {
            setOpen(false);
            apply(next);
          }}
          onClose={() => setOpen(false)}
        />
      ) : null}
    </div>
  );
}
