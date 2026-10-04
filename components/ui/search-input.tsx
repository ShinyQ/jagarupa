"use client";

import * as React from "react";

import { Search, X } from "lucide-react";

import { inputClassName } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/*
  JagaRupa search input: the shared 44px input surface with a leading search
  icon and an optional clear button.
*/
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
        strokeWidth={ICON_STROKE}
        className="pointer-events-none absolute top-1/2 left-3 size-[18px] -translate-y-1/2 text-neutral-fg3"
      />
      <input
        ref={ref}
        type="search"
        value={value}
        className={cn(
          inputClassName,
          "pr-11 pl-10 [&::-webkit-search-cancel-button]:appearance-none",
        )}
        {...props}
      />
      {value && onClear ? (
        <button
          type="button"
          onClick={onClear}
          className="absolute top-1/2 right-1 inline-flex size-9 -translate-y-1/2 items-center justify-center rounded-sm text-neutral-fg3 focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover hover:text-neutral-fg1"
          aria-label="Clear search"
        >
          <X className="size-4" strokeWidth={ICON_STROKE} />
        </button>
      ) : null}
    </div>
  ),
);
SearchInput.displayName = "SearchInput";

export { SearchInput };
