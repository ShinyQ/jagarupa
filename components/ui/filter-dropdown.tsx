"use client";

import * as React from "react";

import { Check, Filter } from "lucide-react";

import { cn } from "@/lib/utils";
import { ICON_STROKE, ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";

/*
  JagaRupa filter dropdown: a 44px sand trigger that turns espresso while any
  option is selected (with a clay count pill), and a flat popover list with
  44px rows and clay checkboxes.
*/
export type FilterOption = {
  value: string;
  label: string;
};

export type FilterDropdownProps = {
  label?: string;
  options: FilterOption[];
  value: string[];
  onChange: (value: string[]) => void;
  className?: string;
};

export function FilterDropdown({
  label = "Filter",
  options,
  value,
  onChange,
  className,
}: FilterDropdownProps) {
  const [open, setOpen] = React.useState(false);
  const ref = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    function handleClick(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node))
        setOpen(false);
    }
    document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, []);

  function toggle(v: string) {
    onChange(value.includes(v) ? value.filter((x) => x !== v) : [...value, v]);
  }

  return (
    <div ref={ref} className={cn("relative inline-block", className)}>
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className={cn(
          "inline-flex h-11 items-center gap-2 rounded-md px-4 text-body font-semibold focus-ring transition-colors duration-150 ease-jr",
          value.length > 0
            ? "bg-foreground text-background hover:bg-foreground/90 active:bg-foreground/80"
            : "bg-neutral-bg3 text-neutral-fg1 hover:bg-neutral-bg4 active:bg-neutral-bg5",
        )}
      >
        <Filter className="size-[18px]" strokeWidth={ICON_STROKE} />
        {label}
        {value.length > 0 ? (
          <span className="flex h-5 min-w-5 items-center justify-center rounded-full bg-primary px-1.5 text-caption leading-none font-semibold text-primary-foreground tabular-nums">
            {value.length}
          </span>
        ) : null}
      </button>
      {open ? (
        <div className="absolute left-0 z-50 mt-1 min-w-56 overflow-hidden rounded-md border border-border-strong bg-popover p-1 text-popover-foreground duration-150 ease-jr animate-in fade-in-0">
          {options.map((opt) => (
            <button
              key={opt.value}
              type="button"
              onClick={() => toggle(opt.value)}
              className="flex min-h-11 w-full items-center gap-3 rounded-sm px-3 text-body text-neutral-fg1 focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed"
            >
              <div
                className={cn(
                  "flex size-5 shrink-0 items-center justify-center rounded-sm border",
                  value.includes(opt.value)
                    ? "border-primary bg-primary text-primary-foreground"
                    : "border-input bg-card",
                )}
              >
                {value.includes(opt.value) ? (
                  <Check className="size-3.5" strokeWidth={ICON_STROKE_BOLD} />
                ) : null}
              </div>
              {opt.label}
            </button>
          ))}
          {value.length > 0 ? (
            <>
              <div className="-mx-1 my-1 h-px bg-neutral-stroke2" />
              <button
                type="button"
                onClick={() => onChange([])}
                className="flex min-h-11 w-full items-center rounded-sm px-3 text-body font-semibold text-brand-foreground focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed"
              >
                Clear all
              </button>
            </>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
