import * as React from "react";

import { cn } from "@/lib/utils";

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
        className="h-1 w-full cursor-pointer appearance-none rounded-full bg-neutral-fg3/40 accent-primary focus-ring disabled:cursor-not-allowed disabled:opacity-50 [&::-moz-range-thumb]:size-5 [&::-moz-range-thumb]:rounded-full [&::-moz-range-thumb]:border-4 [&::-moz-range-thumb]:border-primary [&::-moz-range-thumb]:bg-card [&::-webkit-slider-thumb]:size-5 [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:border-4 [&::-webkit-slider-thumb]:border-primary [&::-webkit-slider-thumb]:bg-card"
        {...props}
      />
      {showValue ? (
        <span className="shrink-0 text-caption text-neutral-fg2 tabular-nums">
          {props.value ?? props.defaultValue}
        </span>
      ) : null}
    </div>
  ),
);
RangeSlider.displayName = "RangeSlider";

export { RangeSlider };
