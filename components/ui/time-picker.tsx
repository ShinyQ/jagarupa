import * as React from "react";

import { Clock } from "lucide-react";

import { inputClassName } from "@/components/ui/input";
import { cn } from "@/lib/utils";

export type TimePickerProps = Omit<
  React.InputHTMLAttributes<HTMLInputElement>,
  "type"
>;

const TimePicker = React.forwardRef<HTMLInputElement, TimePickerProps>(
  ({ className, ...props }, ref) => (
    <div className="relative">
      <input
        ref={ref}
        type="time"
        className={cn(inputClassName, "pr-9", className)}
        {...props}
      />
      <Clock
        aria-hidden
        strokeWidth={1.5}
        className="pointer-events-none absolute top-1/2 right-2.5 size-4 -translate-y-1/2 text-neutral-fg3"
      />
    </div>
  ),
);
TimePicker.displayName = "TimePicker";

export { TimePicker };
