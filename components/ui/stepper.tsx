import * as React from "react";

import { Check } from "lucide-react";

import { cn } from "@/lib/utils";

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
    <div className={cn("flex items-center gap-2", className)}>
      {steps.map((step, i) => {
        const completed = i < activeStep;
        const active = i === activeStep;
        return (
          <React.Fragment key={i}>
            {i > 0 && (
              <div
                className={cn(
                  "h-0.5 flex-1 rounded-full",
                  completed ? "bg-primary" : "bg-neutral-stroke2",
                )}
              />
            )}
            <div className="flex items-center gap-2">
              <div
                className={cn(
                  "flex size-7 shrink-0 items-center justify-center rounded-full text-caption font-semibold transition-colors duration-150 ease-fluent",
                  completed && "bg-primary text-primary-foreground",
                  active &&
                    "border-2 border-primary bg-card text-brand-foreground",
                  !completed &&
                    !active &&
                    "border border-neutral-stroke1 bg-card text-neutral-fg3",
                )}
              >
                {completed ? (
                  <Check className="size-4" strokeWidth={2} />
                ) : (
                  i + 1
                )}
              </div>
              <div className="hidden sm:block">
                <p
                  className={cn(
                    "text-body",
                    active
                      ? "font-semibold text-neutral-fg1"
                      : "text-neutral-fg2",
                  )}
                >
                  {step.label}
                </p>
                {step.description ? (
                  <p className="text-caption text-neutral-fg3">
                    {step.description}
                  </p>
                ) : null}
              </div>
            </div>
          </React.Fragment>
        );
      })}
    </div>
  );
}
