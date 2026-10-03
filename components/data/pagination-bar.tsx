"use client";

import type { ReactNode } from "react";

import { Check, ChevronDown, ChevronLeft, ChevronRight } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { cn } from "@/lib/utils";

/* JagaRupa pagination footer: range caption left, page size menu and 36px
   previous / next buttons (12px radius) right, tabular numerals. */
const PAGE_SIZE_OPTIONS = [10, 15, 25, 50] as const;

export type PaginationBarProps = {
  page: number;
  pageSize: number;
  totalItems: number;
  onPageChange: (page: number) => void;
  onPageSizeChange?: (pageSize: number) => void;
  pageSizeOptions?: readonly number[];
  className?: string;
  /** Localized labels; the English defaults are template leftovers. */
  labels?: PaginationLabels;
};

export type PaginationLabels = {
  range: (from: number, to: number, total: number) => ReactNode;
  page: (page: number, pages: number) => ReactNode;
  previous: string;
  next: string;
};

export function PaginationBar({
  page,
  pageSize,
  totalItems,
  onPageChange,
  onPageSizeChange,
  pageSizeOptions = PAGE_SIZE_OPTIONS,
  className,
  labels,
}: PaginationBarProps) {
  const totalPages = Math.max(1, Math.ceil(totalItems / pageSize));
  const safePage = Math.min(Math.max(1, page), totalPages);
  const from = totalItems === 0 ? 0 : (safePage - 1) * pageSize + 1;
  const to = Math.min(safePage * pageSize, totalItems);

  return (
    <div
      className={cn(
        "flex flex-col gap-2 border-t border-neutral-stroke2 px-4 py-2.5 sm:flex-row sm:items-center sm:justify-between md:px-5",
        className,
      )}
    >
      <p className="metric text-caption text-neutral-fg3">
        {labels ? (
          labels.range(from, to, totalItems)
        ) : (
          <>
            Showing{" "}
            <span className="font-semibold text-neutral-fg1">
              {from}&ndash;{to}
            </span>{" "}
            of{" "}
            <span className="font-semibold text-neutral-fg1">{totalItems}</span>{" "}
            results
          </>
        )}
      </p>
      <div className="flex flex-wrap items-center gap-2">
        {onPageSizeChange ? (
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button
                variant="subtle"
                size="sm"
                className="h-9 gap-1 rounded-md px-3 metric font-normal"
              >
                {pageSize} / page
                <ChevronDown className="size-3.5 text-neutral-fg3" />
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              {pageSizeOptions.map((n) => (
                <DropdownMenuItem
                  key={n}
                  onClick={() => onPageSizeChange(n)}
                  className="justify-between metric"
                >
                  {n} per page
                  {n === pageSize ? (
                    <Check className="size-3.5 text-brand-foreground" />
                  ) : null}
                </DropdownMenuItem>
              ))}
            </DropdownMenuContent>
          </DropdownMenu>
        ) : null}
        <div className="flex items-center gap-1">
          <Button
            variant="subtle"
            size="icon"
            className="size-9 rounded-md"
            aria-label={labels?.previous ?? "Previous page"}
            disabled={safePage <= 1}
            onClick={() => onPageChange(safePage - 1)}
          >
            <ChevronLeft className="size-4" />
          </Button>
          <span className="min-w-16 text-center metric text-caption text-neutral-fg3">
            {labels ? (
              labels.page(safePage, totalPages)
            ) : (
              <>
                <span className="font-semibold text-neutral-fg1">
                  {safePage}
                </span>{" "}
                of {totalPages}
              </>
            )}
          </span>
          <Button
            variant="subtle"
            size="icon"
            className="size-9 rounded-md"
            aria-label={labels?.next ?? "Next page"}
            disabled={safePage >= totalPages}
            onClick={() => onPageChange(safePage + 1)}
          >
            <ChevronRight className="size-4" />
          </Button>
        </div>
      </div>
    </div>
  );
}
