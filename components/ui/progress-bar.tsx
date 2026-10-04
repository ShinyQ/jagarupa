import * as React from "react";

import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

/* JagaRupa ProgressBar: pill track on a neutral well, solid clay fill (teal
   for success). Default height 8px. `gradient` is a DEPRECATED alias of the
   brand fill. */
const progressVariants = cva(
  "h-full rounded-full transition-[width] duration-300 ease-jr motion-reduce:transition-none",
  {
    variants: {
      variant: {
        default: "bg-primary",
        success: "bg-success",
        warning: "bg-status-warning-strong",
        gradient: "bg-primary",
        destructive: "bg-status-danger-strong",
      },
    },
    defaultVariants: { variant: "default" },
  },
);

export interface ProgressBarProps
  extends
    React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof progressVariants> {
  value: number;
  max?: number;
  showLabel?: boolean;
  size?: "sm" | "md" | "lg";
}

const sizeMap = { sm: "h-1", md: "h-2", lg: "h-3" } as const;

const ProgressBar = React.forwardRef<HTMLDivElement, ProgressBarProps>(
  (
    { value, max = 100, variant, showLabel, size = "md", className, ...props },
    ref,
  ) => {
    const pct = Math.min(100, Math.max(0, (value / max) * 100));
    return (
      <div className={cn("flex items-center gap-2", className)} {...props}>
        <div
          ref={ref}
          role="progressbar"
          aria-valuenow={value}
          aria-valuemin={0}
          aria-valuemax={max}
          className={cn(
            "w-full overflow-hidden rounded-full bg-neutral-bg5",
            sizeMap[size],
          )}
        >
          <div
            className={progressVariants({ variant })}
            style={{ width: `${pct}%` }}
          />
        </div>
        {showLabel ? (
          <span className="shrink-0 metric text-caption text-neutral-fg3">
            {Math.round(pct)}%
          </span>
        ) : null}
      </div>
    );
  },
);
ProgressBar.displayName = "ProgressBar";

export { ProgressBar, progressVariants };
