import * as React from "react";

import { Check } from "lucide-react";

import { cn } from "@/lib/utils";

/*
  JagaRupa stepper: one pill segment per step in a single row. Completed and
  current segments fill clay, upcoming ones sit on the neutral well. Each
  segment carries a caption label (truncated so 3 steps fit a 360px screen).
  A "Step 2 of 3" line, if wanted, is up to the caller.
*/

export type StepItem = {
  label: string;
  description?: string;
};

export type StepperProps = {
  steps: StepItem[];
  activeStep: number;
  className?: string;
};

export function Stepper({ steps, activeStep, className }: StepperProps) {
  return (
    <ol className={cn("flex w-full items-start gap-1.5", className)}>
      {steps.map((step, i) => {
        const completed = i < activeStep;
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
                completed || active ? "bg-primary" : "bg-neutral-bg6",
              )}
            />
            <span
              className={cn(
                "flex min-w-0 items-center gap-1 text-caption",
                active
                  ? "font-semibold text-neutral-fg1"
                  : completed
                    ? "text-neutral-fg2"
                    : "text-neutral-fg3",
              )}
            >
              {completed ? (
                <Check
                  aria-hidden
                  className="size-3.5 shrink-0 text-brand-foreground"
                  strokeWidth={2.25}
                />
              ) : null}
              <span className="truncate">{step.label}</span>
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
