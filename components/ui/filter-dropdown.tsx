"use client";

import * as React from "react";

import { Check, ChevronDown } from "lucide-react";

import { cn } from "@/lib/utils";
import { ICON_STROKE, ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";

/*
  JagaRupa filter pills: the ONE control for list filters (no native
  `<select>` forms, no dd/mm/yyyy fields above a list). Both are 44px
  (h-11) rounded-full pills that show the active value and turn clay tint
  while they narrow the view.

  FilterSelect    single choice. A styled native select (keyboard, screen
                  reader and the phone picker for free). The first option
                  is usually the "all" value; pass it as `allValue` so the
                  pill stays neutral while nothing is filtered.

    <FilterSelect label={t("channel")} value={channel} allValue="all"
      onChange={setChannel}
      options={[{ value: "all", label: t("allChannels") }, ...]} />

  FilterDropdown  multiple choice. A pill that opens a flat popover with
                  44px checkbox rows and a clear action. With one value
                  selected the pill reads "Label: Value"; with more it shows
                  a clay count.

    <FilterDropdown label={t("status")} options={...} value={statuses}
      onChange={setStatuses} clearLabel={t("clear")} />

  Lay several pills out in a `flex gap-2 overflow-x-auto` row so they scroll
  sideways on phones.
*/
export type FilterOption = {
  value: string;
  label: string;
};

const pillBase =
  "inline-flex h-11 max-w-64 items-center gap-2 rounded-full border text-body outline-hidden focus-ring transition-colors duration-150 ease-jr disabled:cursor-not-allowed disabled:opacity-60 motion-reduce:transition-none";
const pillIdle =
  "border-neutral-stroke2 bg-card text-neutral-fg1 hover:bg-subtle-hover active:bg-subtle-pressed";
const pillActive =
  "border-transparent bg-brand-subtle font-semibold text-brand-subtle-foreground";

export type FilterSelectProps = {
  /** Accessible name (visually hidden; also the tooltip). */
  label: string;
  options: FilterOption[];
  value: string;
  onChange: (value: string) => void;
  /** The "no filter" value; the pill is neutral while it is selected. */
  allValue?: string;
  id?: string;
  disabled?: boolean;
  "aria-describedby"?: string;
  className?: string;
};

export function FilterSelect({
  label,
  options,
  value,
  onChange,
  allValue,
  id,
  disabled,
  className,
  ...aria
}: FilterSelectProps) {
  const autoId = React.useId();
  const selectId = id ?? autoId;
  const active = allValue === undefined ? false : value !== allValue;
  return (
    <div className={cn("relative shrink-0", className)}>
      <label htmlFor={selectId} className="sr-only">
        {label}
      </label>
      <select
        id={selectId}
        title={label}
        value={value}
        disabled={disabled}
        aria-describedby={aria["aria-describedby"]}
        onChange={(e) => onChange(e.target.value)}
        className={cn(
          pillBase,
          "cursor-pointer appearance-none truncate pr-9 pl-4",
          active ? pillActive : pillIdle,
        )}
      >
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
      <ChevronDown
        aria-hidden
        strokeWidth={ICON_STROKE}
        className={cn(
          "pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2",
          active ? "text-brand-subtle-foreground" : "text-neutral-fg3",
        )}
      />
    </div>
  );
}

export type FilterDropdownProps = {
  label?: string;
  options: FilterOption[];
  value: string[];
  onChange: (value: string[]) => void;
  /** Label of the clear action in the popover. */
  clearLabel?: string;
  className?: string;
};

export function FilterDropdown({
  label = "Filter",
  options,
  value,
  onChange,
  clearLabel = "Clear",
  className,
}: FilterDropdownProps) {
  const [open, setOpen] = React.useState(false);
  const ref = React.useRef<HTMLDivElement>(null);
  const listId = React.useId();

  React.useEffect(() => {
    if (!open) return;
    function handleClick(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node))
        setOpen(false);
    }
    function handleKey(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", handleClick);
    document.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("mousedown", handleClick);
      document.removeEventListener("keydown", handleKey);
    };
  }, [open]);

  function toggle(v: string) {
    onChange(value.includes(v) ? value.filter((x) => x !== v) : [...value, v]);
  }

  const active = value.length > 0;
  const single =
    value.length === 1
      ? options.find((opt) => opt.value === value[0])?.label
      : undefined;

  return (
    <div ref={ref} className={cn("relative inline-block shrink-0", className)}>
      <button
        type="button"
        aria-expanded={open}
        aria-controls={listId}
        onClick={() => setOpen(!open)}
        className={cn(pillBase, "pr-3 pl-4", active ? pillActive : pillIdle)}
      >
        <span className="truncate">
          {single ? `${label}: ${single}` : label}
        </span>
        {value.length > 1 ? (
          <span className="flex h-5 min-w-5 items-center justify-center rounded-full bg-primary px-1.5 text-caption leading-none font-semibold text-primary-foreground tabular-nums">
            {value.length}
          </span>
        ) : null}
        <ChevronDown
          aria-hidden
          strokeWidth={ICON_STROKE}
          className={cn(
            "size-4 shrink-0",
            active ? "text-brand-subtle-foreground" : "text-neutral-fg3",
          )}
        />
      </button>
      {open ? (
        <div
          id={listId}
          role="group"
          aria-label={label}
          className="absolute left-0 z-50 mt-1 min-w-56 overflow-hidden rounded-lg border border-border-strong bg-popover p-1 text-popover-foreground duration-150 ease-jr animate-in fade-in-0"
        >
          {options.map((opt) => {
            const checked = value.includes(opt.value);
            return (
              <button
                key={opt.value}
                type="button"
                role="checkbox"
                aria-checked={checked}
                onClick={() => toggle(opt.value)}
                className="flex min-h-11 w-full items-center gap-3 rounded-sm px-3 text-left text-body text-neutral-fg1 focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed"
              >
                <span
                  aria-hidden
                  className={cn(
                    "flex size-5 shrink-0 items-center justify-center rounded-sm border",
                    checked
                      ? "border-primary bg-primary text-primary-foreground"
                      : "border-input bg-card",
                  )}
                >
                  {checked ? (
                    <Check className="size-3.5" strokeWidth={ICON_STROKE_BOLD} />
                  ) : null}
                </span>
                {opt.label}
              </button>
            );
          })}
          {active ? (
            <>
              <div className="-mx-1 my-1 h-px bg-neutral-stroke2" />
              <button
                type="button"
                onClick={() => onChange([])}
                className="flex min-h-11 w-full items-center rounded-sm px-3 text-body font-semibold text-brand-foreground focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed"
              >
                {clearLabel}
              </button>
            </>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
