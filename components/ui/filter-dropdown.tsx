"use client";

import * as React from "react";

import { Check, Filter } from "lucide-react";

import { cn } from "@/lib/utils";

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
          "inline-flex h-8 items-center gap-1.5 rounded-sm border border-neutral-stroke1 bg-card px-3 text-body font-semibold text-neutral-fg1 focus-ring transition-colors duration-100 ease-fluent hover:bg-subtle-hover active:bg-subtle-pressed",
          value.length > 0 &&
            "border-brand-300 bg-brand-subtle dark:border-brand-700",
        )}
      >
        <Filter className="size-4 text-neutral-fg2" strokeWidth={1.5} />
        {label}
        {value.length > 0 ? (
          <span className="flex h-4 min-w-4 items-center justify-center rounded-full bg-primary px-1 text-2xs font-semibold text-primary-foreground">
            {value.length}
          </span>
        ) : null}
      </button>
      {open ? (
        <div className="absolute left-0 z-50 mt-1 min-w-48 overflow-hidden rounded-md border border-border-strong bg-popover p-1 text-popover-foreground duration-150 animate-in fade-in-0">
          {options.map((opt) => (
            <button
              key={opt.value}
              type="button"
              onClick={() => toggle(opt.value)}
              className="flex w-full items-center gap-2 rounded-sm px-2 py-1.5 text-body text-neutral-fg1 transition-colors duration-100 hover:bg-subtle-hover"
            >
              <div
                className={cn(
                  "flex size-4 shrink-0 items-center justify-center rounded-[2px] border",
                  value.includes(opt.value)
                    ? "border-primary bg-primary text-primary-foreground"
                    : "border-neutral-fg3",
                )}
              >
                {value.includes(opt.value) ? (
                  <Check className="size-3" strokeWidth={2} />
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
                className="flex w-full items-center rounded-sm px-2 py-1.5 text-body text-neutral-fg2 transition-colors duration-100 hover:bg-subtle-hover hover:text-neutral-fg1"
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
