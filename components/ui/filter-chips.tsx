import * as React from "react";

import { X } from "lucide-react";

import { cn } from "@/lib/utils";

export type FilterChip = {
  key: string;
  label: string;
  value: string;
};

export type FilterChipsProps = {
  chips: FilterChip[];
  onRemove: (key: string) => void;
  onClearAll?: () => void;
  className?: string;
};

export function FilterChips({
  chips,
  onRemove,
  onClearAll,
  className,
}: FilterChipsProps) {
  if (chips.length === 0) return null;
  return (
    <div className={cn("flex flex-wrap items-center gap-2", className)}>
      {chips.map((chip) => (
        <span
          key={chip.key}
          className="inline-flex h-6 animate-fade-in items-center gap-1 rounded-sm border border-neutral-stroke2 bg-neutral-bg4 pr-1 pl-2 text-caption text-neutral-fg1"
        >
          <span className="text-neutral-fg3">{chip.label}:</span>
          <span className="font-semibold">{chip.value}</span>
          <button
            type="button"
            onClick={() => onRemove(chip.key)}
            className="ml-0.5 inline-flex size-4 items-center justify-center rounded-sm text-neutral-fg3 focus-ring transition-colors duration-100 hover:bg-subtle-pressed hover:text-neutral-fg1"
            aria-label={`Remove ${chip.label} filter`}
          >
            <X className="size-3" strokeWidth={1.5} />
          </button>
        </span>
      ))}
      {onClearAll && chips.length > 1 ? (
        <button
          type="button"
          onClick={onClearAll}
          className="inline-flex h-6 items-center rounded-sm px-1.5 text-caption text-brand-foreground focus-ring transition-colors duration-100 hover:bg-subtle-hover hover:underline"
        >
          Clear all
        </button>
      ) : null}
    </div>
  );
}
