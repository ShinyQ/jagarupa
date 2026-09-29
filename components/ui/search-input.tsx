"use client";

import * as React from "react";

import { Search, X } from "lucide-react";

import { inputClassName } from "@/components/ui/input";
import { cn } from "@/lib/utils";

export type SearchInputProps = Omit<
  React.InputHTMLAttributes<HTMLInputElement>,
  "type"
> & {
  onClear?: () => void;
};

const SearchInput = React.forwardRef<HTMLInputElement, SearchInputProps>(
  ({ onClear, className, value, ...props }, ref) => (
    <div className={cn("relative", className)}>
      <Search
        aria-hidden
        strokeWidth={1.5}
        className="pointer-events-none absolute top-1/2 left-2 size-4 -translate-y-1/2 text-neutral-fg3"
      />
      <input
        ref={ref}
        type="search"
        value={value}
        className={cn(
          inputClassName,
          "pr-8 pl-8 [&::-webkit-search-cancel-button]:appearance-none",
        )}
        {...props}
      />
      {value && onClear ? (
        <button
          type="button"
          onClick={onClear}
          className="absolute top-1/2 right-1 inline-flex size-6 -translate-y-1/2 items-center justify-center rounded-sm text-neutral-fg3 focus-ring transition-colors duration-100 hover:bg-subtle-hover hover:text-neutral-fg1"
          aria-label="Clear search"
        >
          <X className="size-3.5" strokeWidth={1.5} />
        </button>
      ) : null}
    </div>
  ),
);
SearchInput.displayName = "SearchInput";

export { SearchInput };
