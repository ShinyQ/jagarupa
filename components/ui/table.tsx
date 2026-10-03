"use client";

import * as React from "react";

import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";

import { Checkbox } from "@/components/ui/checkbox";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/*
  JagaRupa table: a sand header row with semibold caption labels (sentence
  case, no tracking), 48px body rows split by 1px warm lines, a fill change
  on hover, a tinted selected fill and tabular numerals throughout.
*/

export interface TableProps extends React.HTMLAttributes<HTMLTableElement> {
  /** Classes for the scroll wrapper, e.g. `max-h-[480px]` to enable the sticky header. */
  containerClassName?: string;
}

const Table = React.forwardRef<HTMLTableElement, TableProps>(
  ({ className, containerClassName, ...props }, ref) => (
    <div
      className={cn(
        "relative w-full scrollbar-thin overflow-auto",
        containerClassName,
      )}
    >
      <table
        ref={ref}
        className={cn(
          "w-full caption-bottom border-separate border-spacing-0 metric text-body text-neutral-fg1",
          className,
        )}
        {...props}
      />
    </div>
  ),
);
Table.displayName = "Table";

const TableHeader = React.forwardRef<
  HTMLTableSectionElement,
  React.HTMLAttributes<HTMLTableSectionElement>
>(({ className, ...props }, ref) => (
  <thead
    ref={ref}
    className={cn(
      "sticky top-0 z-10 bg-neutral-bg3 [&_th]:border-b [&_th]:border-neutral-stroke2 [&_th]:bg-neutral-bg3 [&_tr]:hover:bg-transparent",
      className,
    )}
    {...props}
  />
));
TableHeader.displayName = "TableHeader";

const TableBody = React.forwardRef<
  HTMLTableSectionElement,
  React.HTMLAttributes<HTMLTableSectionElement>
>(({ className, ...props }, ref) => (
  <tbody
    ref={ref}
    className={cn("[&_tr:last-child>td]:border-0", className)}
    {...props}
  />
));
TableBody.displayName = "TableBody";

const TableFooter = React.forwardRef<
  HTMLTableSectionElement,
  React.HTMLAttributes<HTMLTableSectionElement>
>(({ className, ...props }, ref) => (
  <tfoot
    ref={ref}
    className={cn(
      "bg-neutral-bg2 font-semibold [&_td]:border-t [&_td]:border-neutral-stroke2",
      className,
    )}
    {...props}
  />
));
TableFooter.displayName = "TableFooter";

export interface TableRowProps extends React.HTMLAttributes<HTMLTableRowElement> {
  /** Marks the row selected (subtle selected fill, `aria-selected`). */
  selected?: boolean;
}

const TableRow = React.forwardRef<HTMLTableRowElement, TableRowProps>(
  ({ className, selected, ...props }, ref) => (
    <tr
      ref={ref}
      aria-selected={selected}
      data-state={selected ? "selected" : undefined}
      className={cn(
        "group/row transition-colors duration-150 ease-jr hover:bg-subtle-hover data-[state=selected]:bg-brand-subtle data-[state=selected]:hover:bg-brand-subtle motion-reduce:transition-none [&>td]:border-b [&>td]:border-neutral-stroke2",
        className,
      )}
      {...props}
    />
  ),
);
TableRow.displayName = "TableRow";

export type TableSortDirection =
  "asc" | "desc" | "ascending" | "descending" | null | false;

export interface TableHeadProps extends React.ThHTMLAttributes<HTMLTableCellElement> {
  /** Renders the header content as a sort button with a direction arrow. */
  sortable?: boolean;
  /** Current sort direction for this column (null / false = unsorted). */
  sortDirection?: TableSortDirection;
  /** Called when the sortable header is activated. */
  onSort?: () => void;
}

function normalizeSort(d: TableSortDirection | undefined) {
  if (d === "asc" || d === "ascending") return "ascending" as const;
  if (d === "desc" || d === "descending") return "descending" as const;
  return undefined;
}

const TableHead = React.forwardRef<HTMLTableCellElement, TableHeadProps>(
  ({ className, sortable, sortDirection, onSort, children, ...props }, ref) => {
    const sort = normalizeSort(sortDirection);
    const isSortable = sortable || onSort !== undefined;
    const SortIcon =
      sort === "ascending"
        ? ArrowUp
        : sort === "descending"
          ? ArrowDown
          : ArrowUpDown;
    return (
      <th
        ref={ref}
        aria-sort={isSortable ? (sort ?? "none") : undefined}
        className={cn(
          "group/th h-10 px-3 text-left align-middle text-caption font-semibold whitespace-nowrap text-neutral-fg3 has-[[role=checkbox]]:pr-0",
          className,
        )}
        {...props}
      >
        {isSortable ? (
          <button
            type="button"
            onClick={onSort}
            className="-mx-1.5 inline-flex h-8 items-center gap-1 rounded-sm px-1.5 font-semibold text-inherit focus-ring transition-colors duration-150 ease-jr hover:bg-neutral-bg5 hover:text-neutral-fg1 active:bg-neutral-bg6 dark:hover:bg-neutral-bg6 dark:active:bg-neutral-stroke2"
          >
            {children}
            <SortIcon
              aria-hidden
              strokeWidth={ICON_STROKE}
              className={cn(
                "size-3.5 shrink-0 transition-opacity duration-100",
                sort
                  ? "text-neutral-fg1"
                  : "text-neutral-fg3 opacity-0 group-focus-within/th:opacity-100 group-hover/th:opacity-100",
              )}
            />
          </button>
        ) : (
          children
        )}
      </th>
    );
  },
);
TableHead.displayName = "TableHead";

const TableCell = React.forwardRef<
  HTMLTableCellElement,
  React.TdHTMLAttributes<HTMLTableCellElement>
>(({ className, ...props }, ref) => (
  <td
    ref={ref}
    className={cn(
      "h-12 px-3 py-2 align-middle has-[[role=checkbox]]:pr-0",
      className,
    )}
    {...props}
  />
));
TableCell.displayName = "TableCell";

const TableCaption = React.forwardRef<
  HTMLTableCaptionElement,
  React.HTMLAttributes<HTMLTableCaptionElement>
>(({ className, ...props }, ref) => (
  <caption
    ref={ref}
    className={cn("mt-3 text-caption text-neutral-fg3", className)}
    {...props}
  />
));
TableCaption.displayName = "TableCaption";

export interface TableSelectionCellProps extends Omit<
  React.TdHTMLAttributes<HTMLTableCellElement>,
  "onChange"
> {
  checked: boolean;
  onCheckedChange: (checked: boolean) => void;
  /** Mixed state for a "select all" header cell. */
  indeterminate?: boolean;
  /** Accessible label, e.g. "Select row" or "Select all rows". */
  label?: string;
  /** Render as a header cell (`<th>`) for the header row. */
  header?: boolean;
  disabled?: boolean;
}

/** Selection column cell (checkbox). Clicks do not bubble to the row. */
const TableSelectionCell = React.forwardRef<
  HTMLTableCellElement,
  TableSelectionCellProps
>(
  (
    {
      checked,
      onCheckedChange,
      indeterminate = false,
      label = "Select row",
      header = false,
      disabled,
      className,
      onClick,
      ...props
    },
    ref,
  ) => {
    const Comp = header ? "th" : "td";
    return (
      <Comp
        ref={ref}
        onClick={(e) => {
          e.stopPropagation();
          onClick?.(e);
        }}
        className={cn(
          "w-11 px-3 align-middle",
          header ? "h-10 text-left" : "h-12",
          className,
        )}
        {...props}
      >
        <Checkbox
          aria-label={label}
          checked={checked}
          indeterminate={indeterminate}
          disabled={disabled}
          onChange={(e) => onCheckedChange(e.target.checked)}
          className="align-middle"
        />
      </Comp>
    );
  },
);
TableSelectionCell.displayName = "TableSelectionCell";

export {
  Table,
  TableHeader,
  TableBody,
  TableFooter,
  TableHead,
  TableRow,
  TableCell,
  TableCaption,
  TableSelectionCell,
};
