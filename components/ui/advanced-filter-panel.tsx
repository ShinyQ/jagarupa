"use client";

import * as React from "react";

import { SlidersHorizontal, X } from "lucide-react";

import { inputClassName } from "@/components/ui/input";
import { cn } from "@/lib/utils";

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
        "rounded-lg border border-border-strong bg-card",
        className,
      )}
    >
      <button
        type="button"
        onClick={() => setExpanded(!expanded)}
        aria-expanded={expanded}
        className="flex w-full items-center justify-between rounded-lg px-4 py-3 text-body font-semibold text-neutral-fg1 focus-ring transition-colors duration-100 hover:bg-subtle-hover"
      >
        <span className="flex items-center gap-2">
          <SlidersHorizontal
            className="size-4 text-brand-foreground"
            strokeWidth={1.5}
          />
          Advanced Filters
          {activeCount > 0 ? (
            <span className="flex h-4 min-w-4 items-center justify-center rounded-full bg-primary px-1 text-2xs font-semibold text-primary-foreground">
              {activeCount}
            </span>
          ) : null}
        </span>
        <span className="text-caption font-normal text-brand-foreground">
          {expanded ? "Hide" : "Show"}
        </span>
      </button>
      {expanded ? (
        <div className="border-t border-neutral-stroke2 px-4 py-4">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {fields.map((field) => (
              <div key={field.key}>
                <label className="mb-1 block text-body font-semibold text-neutral-fg1">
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
                className="inline-flex h-6 items-center gap-1 rounded-sm px-1.5 text-caption text-brand-foreground focus-ring hover:bg-subtle-hover"
              >
                <X className="size-3" /> Clear all filters
              </button>
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
