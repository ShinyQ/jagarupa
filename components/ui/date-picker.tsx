import * as React from "react";

import { Calendar } from "lucide-react";

import { inputClassName } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/*
  JagaRupa date picker: the shared 44px input surface with a trailing
  calendar icon over the native date control.
*/
export type DatePickerProps = Omit<
  React.InputHTMLAttributes<HTMLInputElement>,
  "type"
>;

const DatePicker = React.forwardRef<HTMLInputElement, DatePickerProps>(
  ({ className, ...props }, ref) => (
    <div className="relative">
      <input
        ref={ref}
        type="date"
        className={cn(inputClassName, "pr-10", className)}
        {...props}
      />
      <Calendar
        aria-hidden
        strokeWidth={ICON_STROKE}
        className="pointer-events-none absolute top-1/2 right-3 size-[18px] -translate-y-1/2 text-neutral-fg3"
      />
    </div>
  ),
);
DatePicker.displayName = "DatePicker";

export { DatePicker };
