import * as React from "react";

import { cn } from "@/lib/utils";

export type InputGroupProps = React.HTMLAttributes<HTMLDivElement> & {
  prefix?: React.ReactNode;
  suffix?: React.ReactNode;
};

const InputGroup = React.forwardRef<HTMLDivElement, InputGroupProps>(
  ({ prefix, suffix, children, className, ...props }, ref) => (
    <div ref={ref} className={cn("flex items-center", className)} {...props}>
      {prefix ? (
        <div className="flex h-8 items-center rounded-l-sm border border-r-0 border-input bg-neutral-bg3 px-2.5 text-body text-neutral-fg2">
          {prefix}
        </div>
      ) : null}
      <div
        className={cn(
          "flex-1 [&_input]:rounded-none",
          prefix && "[&_input]:rounded-l-none",
          suffix && "[&_input]:rounded-r-none",
          !prefix && "[&_input]:rounded-l-sm",
          !suffix && "[&_input]:rounded-r-sm",
        )}
      >
        {children}
      </div>
      {suffix ? (
        <div className="flex h-8 items-center rounded-r-sm border border-l-0 border-input bg-neutral-bg3 px-2.5 text-body text-neutral-fg2">
          {suffix}
        </div>
      ) : null}
    </div>
  ),
);
InputGroup.displayName = "InputGroup";

export { InputGroup };
