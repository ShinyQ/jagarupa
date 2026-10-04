"use client";

import * as React from "react";

import { cn } from "@/lib/utils";

export type SwitchProps = Omit<
  React.InputHTMLAttributes<HTMLInputElement>,
  "type"
> & {
  label?: string;
};

/*
  JagaRupa switch: 44x24 pill track (sand grey off, clay on) with a white
  20px thumb. The hit area extends to 44px tall without changing layout.
*/
const Switch = React.forwardRef<HTMLInputElement, SwitchProps>(
  ({ label, className, ...props }, ref) => {
    const id = React.useId();
    return (
      <label
        htmlFor={props.id ?? id}
        className={cn(
          "inline-flex items-center gap-2.5",
          props.disabled ? "cursor-not-allowed" : "cursor-pointer",
          className,
        )}
      >
        <span className="relative inline-flex h-6 w-11 shrink-0 before:absolute before:inset-x-0 before:-inset-y-2.5 before:content-['']">
          <input
            ref={ref}
            id={props.id ?? id}
            type="checkbox"
            role="switch"
            className="peer sr-only"
            {...props}
          />
          <span
            aria-hidden
            className="absolute inset-0 rounded-full bg-neutral-bg6 transition-colors duration-150 ease-jr peer-checked:bg-primary peer-hover:bg-neutral-stroke1/60 peer-checked:peer-hover:bg-primary-hover peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-[hsl(var(--focus-stroke-inner))] peer-disabled:opacity-50"
          />
          <span
            aria-hidden
            className="pointer-events-none absolute top-0.5 left-0.5 size-5 rounded-full bg-white transition-transform duration-150 ease-jr peer-checked:translate-x-5 peer-disabled:opacity-70"
          />
        </span>
        {label ? (
          <span
            className={cn(
              "text-body text-neutral-fg1",
              props.disabled && "text-neutral-fg3",
            )}
          >
            {label}
          </span>
        ) : null}
      </label>
    );
  },
);
Switch.displayName = "Switch";

export { Switch };
