"use client";

import * as React from "react";

import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";

import { cn } from "@/lib/utils";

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
        "-mx-1.5 inline-flex h-8 items-center gap-1 rounded-sm px-1.5 text-body font-semibold text-neutral-fg2 focus-ring transition-colors duration-100 hover:bg-subtle-hover hover:text-neutral-fg1",
        direction && "text-neutral-fg1",
        className,
      )}
    >
      {label}
      <Icon
        aria-hidden
        strokeWidth={1.5}
        className={cn("size-3.5", !direction && "text-neutral-fg3")}
      />
    </button>
  );
}
