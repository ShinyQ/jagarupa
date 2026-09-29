"use client";

import * as React from "react";

import { cn } from "@/lib/utils";

export type SwitchProps = Omit<
  React.InputHTMLAttributes<HTMLInputElement>,
  "type"
> & {
  label?: string;
};

/** Fluent switch: 40x20 track, 14px thumb, brand fill when on. */
const Switch = React.forwardRef<HTMLInputElement, SwitchProps>(
  ({ label, className, ...props }, ref) => {
    const id = React.useId();
    return (
      <label
        htmlFor={props.id ?? id}
        className={cn(
          "inline-flex items-center gap-2",
          props.disabled ? "cursor-not-allowed" : "cursor-pointer",
          className,
        )}
      >
        <span className="relative inline-flex h-5 w-10 shrink-0">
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
            className="absolute inset-0 rounded-full border border-neutral-fg3 bg-transparent transition-colors duration-100 ease-fluent peer-checked:border-transparent peer-checked:bg-primary peer-hover:border-neutral-fg2 peer-checked:peer-hover:bg-primary-hover peer-focus-visible:outline-2 peer-focus-visible:outline-offset-1 peer-focus-visible:outline-[hsl(var(--focus-stroke-inner))] peer-disabled:border-neutral-stroke1 peer-disabled:bg-neutral-bg3"
          />
          <span
            aria-hidden
            className="pointer-events-none absolute top-[3px] left-[3px] size-3.5 rounded-full bg-neutral-fg3 transition-[transform,background-color] duration-150 ease-fluent peer-checked:translate-x-5 peer-checked:bg-primary-foreground peer-hover:bg-neutral-fg2 peer-checked:peer-hover:bg-primary-foreground peer-disabled:bg-neutral-stroke1"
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
