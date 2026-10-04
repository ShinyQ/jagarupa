"use client";

import * as React from "react";

import { Minus, Plus } from "lucide-react";

import {
  inputDisabledClassName,
  inputFocusWithinClassName,
  inputSurfaceClassName,
} from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/*
  JagaRupa number input: the shared 44px input surface with 44px wide
  decrement and increment cells separated by 1px lines.
*/
export type NumberInputProps = Omit<
  React.InputHTMLAttributes<HTMLInputElement>,
  "type" | "onChange"
> & {
  onChange?: (value: number | undefined) => void;
};

const stepButton =
  "flex h-full w-11 shrink-0 items-center justify-center text-neutral-fg2 transition-colors duration-150 ease-jr hover:bg-subtle-hover hover:text-neutral-fg1 active:bg-subtle-pressed disabled:pointer-events-none disabled:opacity-40";

const NumberInput = React.forwardRef<HTMLInputElement, NumberInputProps>(
  ({ className, min, max, step = 1, value, onChange, ...props }, ref) => {
    const numStep = Number(step);

    function adjust(delta: number) {
      const current = Number(value ?? 0);
      let next = current + delta;
      if (min !== undefined) next = Math.max(Number(min), next);
      if (max !== undefined) next = Math.min(Number(max), next);
      onChange?.(next);
    }

    return (
      <div
        className={cn(
          "flex h-11 items-stretch overflow-hidden",
          inputSurfaceClassName,
          inputFocusWithinClassName,
          props.disabled && "cursor-not-allowed bg-neutral-bg3",
        )}
      >
        <button
          type="button"
          tabIndex={-1}
          aria-label="Decrease"
          onClick={() => adjust(-numStep)}
          className={cn(stepButton, "border-r border-neutral-stroke2")}
          disabled={
            props.disabled ||
            (min !== undefined && Number(value) <= Number(min))
          }
        >
          <Minus className="size-4" strokeWidth={ICON_STROKE} />
        </button>
        <input
          ref={ref}
          type="number"
          value={value}
          min={min}
          max={max}
          step={step}
          onChange={(e) =>
            onChange?.(
              e.target.value === "" ? undefined : Number(e.target.value),
            )
          }
          className={cn(
            "flex w-full min-w-0 bg-transparent px-2 text-center text-body tabular-nums outline-none placeholder:text-neutral-fg3 [&::-webkit-inner-spin-button]:appearance-none [&::-webkit-outer-spin-button]:appearance-none",
            inputDisabledClassName,
            "disabled:bg-transparent",
            className,
          )}
          {...props}
        />
        <button
          type="button"
          tabIndex={-1}
          aria-label="Increase"
          onClick={() => adjust(numStep)}
          className={cn(stepButton, "border-l border-neutral-stroke2")}
          disabled={
            props.disabled ||
            (max !== undefined && Number(value) >= Number(max))
          }
        >
          <Plus className="size-4" strokeWidth={ICON_STROKE} />
        </button>
      </div>
    );
  },
);
NumberInput.displayName = "NumberInput";

export { NumberInput };
