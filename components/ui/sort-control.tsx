"use client";

import * as React from "react";

import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";

import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/*
  JagaRupa sort control for table headers: a compact text button with a sand
  hover fill; the direction arrow turns clay when a sort is active.
*/
export type SortDirection = "asc" | "desc" | null;

export type SortControlProps = {
  label: string;
  direction: SortDirection;
  onSort: (direction: SortDirection) => void;
  className?: string;
};

export function SortControl({
  label,
  direction,
  onSort,
  className,
}: SortControlProps) {
  function cycle() {
    if (direction === null) onSort("asc");
    else if (direction === "asc") onSort("desc");
    else onSort(null);
  }

  const Icon =
    direction === "asc"
      ? ArrowUp
      : direction === "desc"
        ? ArrowDown
        : ArrowUpDown;

  return (
    <button
      type="button"
      onClick={cycle}
      className={cn(
        "-mx-2 inline-flex h-9 items-center gap-1.5 rounded-sm px-2 text-body font-semibold text-neutral-fg2 focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover hover:text-neutral-fg1 active:bg-subtle-pressed",
        direction && "text-neutral-fg1",
        className,
      )}
    >
      {label}
      <Icon
        aria-hidden
        strokeWidth={ICON_STROKE}
        className={cn(
          "size-4",
          direction ? "text-brand-foreground" : "text-neutral-fg3",
        )}
      />
    </button>
  );
}
