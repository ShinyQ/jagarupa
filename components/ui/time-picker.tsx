import * as React from "react";

import { Clock } from "lucide-react";

import { inputClassName } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/*
  JagaRupa time picker: the shared 44px input surface with a trailing
  clock icon over the native time control.
*/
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
        className={cn(inputClassName, "pr-10", className)}
        {...props}
      />
      <Clock
        aria-hidden
        strokeWidth={ICON_STROKE}
        className="pointer-events-none absolute top-1/2 right-3 size-[18px] -translate-y-1/2 text-neutral-fg3"
      />
    </div>
  ),
);
TimePicker.displayName = "TimePicker";

export { TimePicker };
