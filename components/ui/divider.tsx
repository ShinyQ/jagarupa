import * as React from "react";

import { cn } from "@/lib/utils";

export type DividerProps = React.HTMLAttributes<HTMLDivElement> & {
  label?: string;
  orientation?: "horizontal" | "vertical";
};

const Divider = React.forwardRef<HTMLDivElement, DividerProps>(
  ({ label, orientation = "horizontal", className, ...props }, ref) => {
    if (orientation === "vertical") {
      return (
        <div
          ref={ref}
          role="separator"
          aria-orientation="vertical"
          className={cn(
            "mx-2 inline-block h-full w-px bg-neutral-stroke2",
            className,
          )}
          {...props}
        />
      );
    }

    if (label) {
      return (
        <div
          ref={ref}
          role="separator"
          className={cn("flex items-center gap-3", className)}
          {...props}
        >
          <div className="h-px flex-1 bg-neutral-stroke2" />
          <span className="text-caption text-neutral-fg3">{label}</span>
          <div className="h-px flex-1 bg-neutral-stroke2" />
        </div>
      );
    }

    return (
      <div
        ref={ref}
        role="separator"
        className={cn("h-px w-full bg-neutral-stroke2", className)}
        {...props}
      />
    );
  },
);
Divider.displayName = "Divider";

export { Divider };
