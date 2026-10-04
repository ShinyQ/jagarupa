import * as React from "react";

import { X } from "lucide-react";

import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/*
  JagaRupa applied-filter chips: 36px sand pills (44px hit area on the remove
  control), caption semibold, with a muted key and an espresso value.
*/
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
          className="inline-flex h-9 animate-fade-in items-center gap-1 rounded-full bg-neutral-bg3 pr-1 pl-3 text-caption font-semibold text-neutral-fg1"
        >
          <span className="font-medium text-neutral-fg3">{chip.label}:</span>
          <span className="font-semibold">{chip.value}</span>
          <button
            type="button"
            onClick={() => onRemove(chip.key)}
            className="relative ml-0.5 inline-flex size-7 items-center justify-center rounded-full text-neutral-fg2 focus-ring transition-colors duration-150 ease-jr before:absolute before:-inset-2 before:content-[''] hover:bg-neutral-bg5 hover:text-neutral-fg1"
            aria-label={`Remove ${chip.label} filter`}
          >
            <X className="size-4" strokeWidth={ICON_STROKE} />
          </button>
        </span>
      ))}
      {onClearAll && chips.length > 1 ? (
        <button
          type="button"
          onClick={onClearAll}
          className="relative inline-flex h-9 items-center rounded-full px-3 text-caption font-semibold text-brand-foreground underline-offset-4 focus-ring transition-colors duration-150 ease-jr before:absolute before:inset-x-0 before:-inset-y-1 before:content-[''] hover:bg-subtle-hover hover:underline"
        >
          Clear all
        </button>
      ) : null}
    </div>
  );
}
