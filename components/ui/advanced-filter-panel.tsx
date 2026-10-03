"use client";

import * as React from "react";

import { SlidersHorizontal, X } from "lucide-react";

import { inputClassName } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/*
  JagaRupa advanced filter panel: a white card with a 1px line, a 44px
  disclosure header (sand hover fill, clay count pill) and a grid of 44px
  inputs when expanded.
*/
export type FilterField = {
  key: string;
  label: string;
  type: "text" | "select" | "date";
  options?: { value: string; label: string }[];
};

export type AdvancedFilterPanelProps = {
  fields: FilterField[];
  values: Record<string, string>;
  onChange: (values: Record<string, string>) => void;
  onReset?: () => void;
  className?: string;
};

export function AdvancedFilterPanel({
  fields,
  values,
  onChange,
  onReset,
  className,
}: AdvancedFilterPanelProps) {
  const [expanded, setExpanded] = React.useState(false);
  const activeCount = Object.values(values).filter(Boolean).length;

  function updateField(key: string, val: string) {
    onChange({ ...values, [key]: val });
  }

  return (
    <div
      className={cn(
        "rounded-lg border border-neutral-stroke2 bg-card",
        className,
      )}
    >
      <button
        type="button"
        onClick={() => setExpanded(!expanded)}
        aria-expanded={expanded}
        className="flex min-h-14 w-full items-center justify-between rounded-lg px-4 py-3 text-body font-semibold text-neutral-fg1 focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed"
      >
        <span className="flex items-center gap-2">
          <SlidersHorizontal
            className="size-[18px] text-neutral-fg2"
            strokeWidth={ICON_STROKE}
          />
          Advanced Filters
          {activeCount > 0 ? (
            <span className="flex h-5 min-w-5 items-center justify-center rounded-full bg-primary px-1.5 text-caption leading-none font-semibold text-primary-foreground tabular-nums">
              {activeCount}
            </span>
          ) : null}
        </span>
        <span className="text-caption font-semibold text-brand-foreground">
          {expanded ? "Hide" : "Show"}
        </span>
      </button>
      {expanded ? (
        <div className="border-t border-neutral-stroke2 px-4 py-4">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {fields.map((field) => (
              <div key={field.key}>
                <label className="mb-1.5 block text-body font-semibold text-neutral-fg1">
                  {field.label}
                </label>
                {field.type === "select" && field.options ? (
                  <select
                    value={values[field.key] ?? ""}
                    onChange={(e) => updateField(field.key, e.target.value)}
                    className={cn(inputClassName, "appearance-none")}
                  >
                    <option value="">All</option>
                    {field.options.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                ) : (
                  <input
                    type={field.type}
                    value={values[field.key] ?? ""}
                    onChange={(e) => updateField(field.key, e.target.value)}
                    className={inputClassName}
                    placeholder={`Filter by ${field.label.toLowerCase()}`}
                  />
                )}
              </div>
            ))}
          </div>
          {onReset && activeCount > 0 ? (
            <div className="mt-4 flex justify-end">
              <button
                type="button"
                onClick={onReset}
                className="inline-flex h-9 items-center gap-1.5 rounded-sm px-3 text-caption font-semibold text-brand-foreground focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed"
              >
                <X className="size-4" strokeWidth={ICON_STROKE} /> Clear all filters
              </button>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
