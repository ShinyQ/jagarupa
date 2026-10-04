import * as React from "react";

import { CircleAlert, Check } from "lucide-react";

import { cn } from "@/lib/utils";
import { ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";

/*
  JagaRupa stepper: one pill segment per step in a single row. Completed and
  current segments fill clay, upcoming ones sit on the neutral well. Each
  segment carries a caption label (truncated so 3 steps fit a 360px screen).
  Steps listed in `errorSteps` turn crimson with an alert glyph and announce
  `errorLabel` to screen readers. A "Step 2 of 3" line is up to the caller.
*/

export type StepItem = {
  label: string;
  description?: string;
};

export type StepperProps = {
  steps: StepItem[];
  activeStep: number;
  /** Zero-based indexes of steps that hold an issue the seller must fix. */
  errorSteps?: readonly number[];
  /** Screen-reader text appended to a step in error, e.g. "needs attention". */
  errorLabel?: string;
  className?: string;
};

export function Stepper({
  steps,
  activeStep,
  errorSteps,
  errorLabel,
  className,
}: StepperProps) {
  return (
    <ol className={cn("flex w-full items-start gap-1.5", className)}>
      {steps.map((step, i) => {
        const error = errorSteps?.includes(i) ?? false;
        const completed = i < activeStep && !error;
        const active = i === activeStep;
        return (
          <li
            key={i}
            aria-current={active ? "step" : undefined}
            className="flex min-w-0 flex-1 flex-col gap-1.5"
          >
            <span
              aria-hidden
              className={cn(
                "h-1.5 w-full rounded-full transition-colors duration-200 ease-jr motion-reduce:transition-none",
                error
                  ? "bg-destructive"
                  : completed || active
                    ? "bg-primary"
                    : "bg-neutral-bg6",
              )}
            />
            <span
              className={cn(
                "flex min-w-0 items-center gap-1 text-caption",
                error
                  ? "font-semibold text-status-danger-fg"
                  : active
                  ? "font-semibold text-neutral-fg1"
                  : completed
                    ? "text-neutral-fg2"
                    : "text-neutral-fg3",
              )}
            >
              {error ? (
                <CircleAlert
                  aria-hidden
                  className="size-3.5 shrink-0"
                  strokeWidth={ICON_STROKE_BOLD}
                />
              ) : completed ? (
                <Check
                  aria-hidden
                  className="size-3.5 shrink-0 text-brand-foreground"
                  strokeWidth={ICON_STROKE_BOLD}
                />
              ) : null}
              <span className="truncate">{step.label}</span>
              {error && errorLabel ? (
                <span className="sr-only">{`, ${errorLabel}`}</span>
              ) : null}
            </span>
            {step.description ? (
              <span className="hidden truncate text-caption text-neutral-fg3 sm:block">
                {step.description}
              </span>
            ) : null}
          </li>
        );
      })}
    </ol>
  );
}
