"use client";

import { useState } from "react";

import dynamic from "next/dynamic";

import { SlidersHorizontal } from "lucide-react";
import { useTranslations } from "next-intl";

import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { activeFilterCount, type LibraryFilters } from "@/lib/library/filters";
import { cn } from "@/lib/utils";

export type ProductOption = { id: string; name: string };

const FilterDrawer = dynamic(() => import("./filter-drawer"), { ssr: false });

/**
 * Filter sheet trigger (FR-032). The drawer is loaded on first open to keep
 * the seller first-load budget.
 */
export function FilterSheet({
  filters,
  products,
}: {
  filters: LibraryFilters;
  products: ProductOption[];
}) {
  const t = useTranslations("library");
  const [open, setOpen] = useState(false);
  const active = activeFilterCount(filters);

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-label={
          active > 0
            ? `${t("filter.open")}, ${t("filter.active", { count: active })}`
            : undefined
        }
        className={cn(
          "inline-flex h-11 shrink-0 items-center gap-2 rounded-full border pr-3 pl-4 text-body outline-hidden focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none",
          active > 0
            ? "border-transparent bg-brand-subtle font-semibold text-brand-subtle-foreground"
            : "border-neutral-stroke2 bg-card text-neutral-fg1 hover:bg-subtle-hover active:bg-subtle-pressed",
        )}
      >
        <SlidersHorizontal
          aria-hidden
          strokeWidth={ICON_STROKE}
          className="size-4 shrink-0"
        />
        {t("filter.open")}
        {active > 0 ? (
          <span className="flex h-5 min-w-5 items-center justify-center rounded-full bg-primary px-1.5 text-caption leading-none font-semibold text-primary-foreground tabular-nums">
            {active}
          </span>
        ) : null}
      </button>
      {open ? (
        <FilterDrawer
          filters={filters}
          products={products}
          onClose={() => setOpen(false)}
        />
      ) : null}
    </>
  );
}
