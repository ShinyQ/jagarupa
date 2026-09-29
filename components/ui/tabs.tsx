"use client";

import * as React from "react";

import { cn } from "@/lib/utils";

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
   * `underline` (default) is the Fluent TabList: transparent tabs with a 3px
   * brand indicator under the selected tab. `pill` is the Fluent subtle
   * filled variant: the selected tab gets a neutral selected fill.
   */
  variant?: "underline" | "pill";
  /** Visual density. `default` is 40px, `sm` is 32px. */
  size?: "sm" | "default";
};

export function Tabs({
  items,
  value,
  onValueChange,
  className,
  variant = "underline",
  size = "default",
}: TabsProps) {
  const isPill = variant === "pill";
  return (
    <div
      role="tablist"
      data-variant={variant}
      className={cn(
        "scrollbar-none flex max-w-full items-center overflow-x-auto",
        isPill ? "inline-flex w-fit gap-1" : "gap-0.5",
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
              "group/tab relative inline-flex shrink-0 items-center justify-center gap-1.5 rounded-sm text-body whitespace-nowrap focus-ring transition-[color,background-color] duration-100 ease-fluent [&_svg]:size-4 [&_svg]:shrink-0 [&_svg]:stroke-[1.5]",
              size === "sm" ? "h-8 px-2" : "h-10 px-3",
              active
                ? "font-semibold text-neutral-fg1 [&_svg]:text-brand-foreground"
                : "text-neutral-fg2 hover:text-neutral-fg1",
              isPill &&
                (active
                  ? "bg-subtle-selected"
                  : "hover:bg-subtle-hover active:bg-subtle-pressed"),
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
                  "pointer-events-none absolute bottom-0 h-[3px] rounded-full transition-[background-color,opacity] duration-150 ease-fluent",
                  size === "sm" ? "inset-x-2" : "inset-x-3",
                  active
                    ? "bg-primary opacity-100"
                    : "bg-neutral-stroke1 opacity-0 group-hover/tab:opacity-100",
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
