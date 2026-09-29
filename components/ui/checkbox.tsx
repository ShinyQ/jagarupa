"use client";

import * as React from "react";

import { Check, Minus } from "lucide-react";

import { cn } from "@/lib/utils";

export type CheckboxProps = Omit<
  React.InputHTMLAttributes<HTMLInputElement>,
  "type"
> & {
  label?: string;
  /** Renders the mixed (partially selected) state, e.g. a "select all" header. */
  indeterminate?: boolean;
};

const Checkbox = React.forwardRef<HTMLInputElement, CheckboxProps>(
  ({ label, className, indeterminate = false, ...props }, ref) => {
    const id = React.useId();
    const innerRef = React.useRef<HTMLInputElement | null>(null);

    React.useEffect(() => {
      if (innerRef.current) innerRef.current.indeterminate = indeterminate;
    }, [indeterminate]);

    const setRefs = React.useCallback(
      (node: HTMLInputElement | null) => {
        innerRef.current = node;
        if (typeof ref === "function") ref(node);
        else if (ref) ref.current = node;
      },
      [ref],
    );

    return (
      <label
        htmlFor={props.id ?? id}
        className={cn(
          "inline-flex items-center gap-2 text-body text-neutral-fg1",
          props.disabled ? "cursor-not-allowed" : "cursor-pointer",
          className,
        )}
      >
        <span className="relative inline-flex size-4 shrink-0">
          <input
            ref={setRefs}
            id={props.id ?? id}
            type="checkbox"
            className="peer sr-only"
            {...props}
          />
          <span
            aria-hidden
            className="absolute inset-0 rounded-[2px] border border-neutral-fg3 bg-card transition-colors duration-100 ease-fluent peer-checked:border-primary peer-checked:bg-primary peer-indeterminate:border-primary peer-indeterminate:bg-card peer-hover:border-neutral-fg2 peer-checked:peer-hover:border-primary-hover peer-checked:peer-hover:bg-primary-hover peer-focus-visible:outline-2 peer-focus-visible:outline-offset-1 peer-focus-visible:outline-[hsl(var(--focus-stroke-inner))] peer-disabled:border-neutral-stroke1 peer-disabled:bg-neutral-bg3"
          />
          <Check
            aria-hidden
            strokeWidth={2.5}
            className="pointer-events-none absolute inset-0 m-auto hidden size-3 text-primary-foreground peer-checked:block peer-indeterminate:hidden"
          />
          <Minus
            aria-hidden
            strokeWidth={3}
            className="pointer-events-none absolute inset-0 m-auto hidden size-2.5 text-primary peer-indeterminate:block"
          />
        </span>
        {label ? (
          <span className={cn(props.disabled && "text-neutral-fg3")}>
            {label}
          </span>
        ) : null}
      </label>
    );
  },
);
Checkbox.displayName = "Checkbox";

export { Checkbox };
