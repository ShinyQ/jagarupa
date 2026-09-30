"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";

import { SlidersHorizontal } from "lucide-react";

import { Button } from "@/components/ui/button";
import { activeFilterCount, type LibraryFilters } from "@/lib/library/filters";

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
      <Button
        type="button"
        variant="outline"
        className="min-h-11"
        onClick={() => setOpen(true)}
        aria-haspopup="dialog"
        aria-expanded={open}
      >
        <SlidersHorizontal aria-hidden />
        {t("filter.open")}
        {active > 0 ? (
          <span className="rounded-sm bg-brand-subtle px-1.5 text-caption text-brand-subtle-foreground tabular-nums">
            {t("filter.active", { count: active })}
          </span>
        ) : null}
      </Button>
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
