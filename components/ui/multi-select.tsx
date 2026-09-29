"use client";

import * as React from "react";

import { Check, ChevronDown, X } from "lucide-react";

import {
  inputFocusClassName,
  inputSurfaceClassName,
} from "@/components/ui/input";
import { cn } from "@/lib/utils";

export type MultiSelectOption = {
  value: string;
  label: string;
};

export type MultiSelectProps = {
  options: MultiSelectOption[];
  value: string[];
  onChange: (value: string[]) => void;
  placeholder?: string;
  disabled?: boolean;
  className?: string;
};

export function MultiSelect({
  options,
  value,
  onChange,
  placeholder = "Select...",
  disabled,
  className,
}: MultiSelectProps) {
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

  const selected = options.filter((o) => value.includes(o.value));

  return (
    <div ref={ref} className={cn("relative", className)}>
      {/*
        Rendered as a role="button" div rather than a native <button> so the
        per-chip remove controls below can be real <button>s (a <button> cannot
        legally contain another <button>; that causes a hydration error).
      */}
      <div
        role="button"
        tabIndex={disabled ? -1 : 0}
        aria-expanded={open}
        aria-disabled={disabled || undefined}
        onClick={disabled ? undefined : () => setOpen(!open)}
        onKeyDown={
          disabled
            ? undefined
            : (e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  setOpen(!open);
                }
              }
        }
        className={cn(
          "flex min-h-8 w-full flex-wrap items-center gap-1 px-1.5 py-1",
          inputSurfaceClassName,
          inputFocusClassName,
          open && "border-primary",
          disabled
            ? "cursor-not-allowed border-neutral-stroke2 bg-neutral-bg3 text-neutral-fg3"
            : "cursor-pointer",
        )}
      >
        {selected.length === 0 ? (
          <span className="px-1 text-neutral-fg3">{placeholder}</span>
        ) : (
          selected.map((s) => (
            <span
              key={s.value}
              className="inline-flex h-5 items-center gap-0.5 rounded-sm border border-neutral-stroke2 bg-neutral-bg3 pl-1.5 text-caption text-neutral-fg1"
            >
              {s.label}
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  toggle(s.value);
                }}
                aria-label={`Remove ${s.label}`}
                className="inline-flex size-4 items-center justify-center rounded-sm text-neutral-fg3 hover:bg-subtle-pressed hover:text-neutral-fg1"
              >
                <X className="size-3" />
              </button>
            </span>
          ))
        )}
        <ChevronDown
          strokeWidth={1.5}
          className="mr-1 ml-auto size-4 shrink-0 text-neutral-fg3"
        />
      </div>
      {open ? (
        <div className="absolute z-50 mt-1 max-h-60 w-full scrollbar-thin overflow-auto rounded-md border border-border-strong bg-popover p-1 text-popover-foreground duration-150 animate-in fade-in-0">
          {options.map((opt) => (
            <button
              key={opt.value}
              type="button"
              onClick={() => toggle(opt.value)}
              className={cn(
                "flex w-full items-center gap-2 rounded-sm px-2 py-1.5 text-body text-neutral-fg1 transition-colors duration-100 hover:bg-subtle-hover",
                value.includes(opt.value) && "font-semibold",
              )}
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
        </div>
      ) : null}
    </div>
  );
}
