import * as React from "react";

import { cn } from "@/lib/utils";

/*
  JagaRupa range slider: 44px hit area around a 6px sand grey track, clay fill
  where supported, and a 20px thumb with a clay ring.
*/
export type RangeSliderProps = Omit<
  React.InputHTMLAttributes<HTMLInputElement>,
  "type"
> & {
  showValue?: boolean;
};

const RangeSlider = React.forwardRef<HTMLInputElement, RangeSliderProps>(
  ({ showValue, className, ...props }, ref) => (
    <div className={cn("flex items-center gap-3", className)}>
      <input
        ref={ref}
        type="range"
        className="h-11 w-full cursor-pointer appearance-none rounded-md bg-transparent accent-primary focus-ring disabled:cursor-not-allowed disabled:opacity-50 [&::-moz-range-progress]:h-1.5 [&::-moz-range-progress]:rounded-full [&::-moz-range-progress]:bg-primary [&::-moz-range-thumb]:size-5 [&::-moz-range-thumb]:rounded-full [&::-moz-range-thumb]:border-4 [&::-moz-range-thumb]:border-primary [&::-moz-range-thumb]:bg-card [&::-moz-range-track]:h-1.5 [&::-moz-range-track]:rounded-full [&::-moz-range-track]:bg-neutral-bg6 [&::-webkit-slider-runnable-track]:h-1.5 [&::-webkit-slider-runnable-track]:rounded-full [&::-webkit-slider-runnable-track]:bg-neutral-bg6 [&::-webkit-slider-thumb]:-mt-[7px] [&::-webkit-slider-thumb]:size-5 [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:border-4 [&::-webkit-slider-thumb]:border-primary [&::-webkit-slider-thumb]:bg-card"
        {...props}
      />
      {showValue ? (
        <span className="min-w-8 shrink-0 text-right text-caption text-neutral-fg2 tabular-nums">
          {props.value ?? props.defaultValue}
        </span>
      ) : null}
    </div>
  ),
);
RangeSlider.displayName = "RangeSlider";

export { RangeSlider };
