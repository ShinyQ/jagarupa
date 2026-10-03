"use client";

import * as React from "react";

import { cn } from "@/lib/utils";

/*
  JagaRupa tabs. `pill` (default) is the segmented control: a sand well with
  a 4px inset where the selected segment becomes a flat white surface with
  semibold espresso text. `underline` is the line look: transparent tabs with
  a 3px clay bar under the selected label.
*/
export type TabItem = {
  value: string;
  label: React.ReactNode;
  disabled?: boolean;
};

export type TabsProps = {
  items: TabItem[];
  value: string;
  onValueChange: (value: string) => void;
  className?: string;
  /**
   * `pill` (default) is the segmented control (sand well, white selected
   * segment). `underline` is the line look with a 3px clay bar under the
   * selected tab.
   */
  variant?: "underline" | "pill";
  /**
   * Visual density. Segmented: `default` 36px segments (44px with the well),
   * `sm` 32px. Underline: `default` 44px, `sm` 36px.
   */
  size?: "sm" | "default";
};

export function Tabs({
  items,
  value,
  onValueChange,
  className,
  variant = "pill",
  size = "default",
}: TabsProps) {
  const isPill = variant === "pill";
  return (
    <div
      role="tablist"
      data-variant={variant}
      className={cn(
        "scrollbar-none flex max-w-full items-center overflow-x-auto",
        isPill
          ? "inline-flex w-fit gap-1 rounded-md bg-neutral-bg3 p-1"
          : "gap-1",
        className,
      )}
    >
      {items.map((item) => {
        const active = value === item.value;
        const text = typeof item.label === "string" ? item.label : undefined;
        return (
          <button
            key={item.value}
            role="tab"
            type="button"
            aria-selected={active}
            data-state={active ? "active" : "inactive"}
            disabled={item.disabled}
            onClick={() => onValueChange(item.value)}
            className={cn(
              "group/tab relative inline-flex shrink-0 items-center justify-center gap-2 text-body whitespace-nowrap focus-ring transition-[color,background-color] duration-150 ease-jr [&_svg]:size-[18px] [&_svg]:shrink-0 [&_svg]:stroke-[1.75]",
              isPill
                ? cn("rounded-[10px]", size === "sm" ? "h-8 px-3" : "h-9 px-4")
                : cn("rounded-sm", size === "sm" ? "h-9 px-3" : "h-11 px-4"),
              active
                ? "font-semibold text-neutral-fg1"
                : "text-neutral-fg2 hover:text-neutral-fg1",
              isPill &&
                (active
                  ? "bg-card"
                  : "hover:bg-neutral-bg4 active:bg-neutral-bg5"),
              !isPill && active && "[&_svg]:text-brand-foreground",
              item.disabled && "pointer-events-none text-neutral-fg3/70",
            )}
          >
            {text ? (
              // Reserves the semibold width so selecting a tab does not shift its neighbors.
              <span
                data-text={text}
                className="inline-flex flex-col after:invisible after:h-0 after:overflow-hidden after:font-semibold after:content-[attr(data-text)]"
              >
                {text}
              </span>
            ) : (
              item.label
            )}
            {!isPill ? (
              <span
                aria-hidden
                className={cn(
                  "pointer-events-none absolute bottom-0 h-[3px] rounded-full transition-[background-color,opacity] duration-150 ease-jr",
                  size === "sm" ? "inset-x-3" : "inset-x-4",
                  active
                    ? "bg-primary opacity-100"
                    : "bg-neutral-bg6 opacity-0 group-hover/tab:opacity-100",
                )}
              />
            ) : null}
          </button>
        );
      })}
    </div>
  );
}

export function TabPanel({
  children,
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div role="tabpanel" className={cn("py-4", className)} {...props}>
      {children}
    </div>
  );
}
