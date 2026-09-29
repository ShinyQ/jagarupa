import * as React from "react";

import { Calendar } from "lucide-react";

import { inputClassName } from "@/components/ui/input";
import { cn } from "@/lib/utils";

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
        className={cn(inputClassName, "pr-9", className)}
        {...props}
      />
      <Calendar
        aria-hidden
        strokeWidth={1.5}
        className="pointer-events-none absolute top-1/2 right-2.5 size-4 -translate-y-1/2 text-neutral-fg3"
      />
    </div>
  ),
);
DatePicker.displayName = "DatePicker";

export { DatePicker };
