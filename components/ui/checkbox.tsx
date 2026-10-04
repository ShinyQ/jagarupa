"use client";

import * as React from "react";

import { Check, Minus } from "lucide-react";

import { cn } from "@/lib/utils";
import { ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";

/*
  JagaRupa checkbox: 20px box with a 6px radius, 1px input border, clay fill
  with a white check when checked (mixed state uses the same clay fill with a
  white dash). The hit area extends to 44px without changing layout.
*/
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
          "inline-flex items-center gap-2.5 text-body text-neutral-fg1",
          props.disabled ? "cursor-not-allowed" : "cursor-pointer",
          className,
        )}
      >
        <span className="relative inline-flex size-5 shrink-0 before:absolute before:-inset-3 before:content-['']">
          <input
            ref={setRefs}
            id={props.id ?? id}
            type="checkbox"
            className="peer sr-only"
            {...props}
          />
          <span
            aria-hidden
            className="absolute inset-0 rounded-sm border border-input bg-card transition-colors duration-150 ease-jr peer-checked:border-primary peer-checked:bg-primary peer-indeterminate:border-primary peer-indeterminate:bg-primary peer-hover:border-neutral-fg3 peer-checked:peer-hover:border-primary-hover peer-checked:peer-hover:bg-primary-hover peer-indeterminate:peer-hover:border-primary-hover peer-indeterminate:peer-hover:bg-primary-hover peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-[hsl(var(--focus-stroke-inner))] peer-disabled:border-neutral-stroke2 peer-disabled:bg-neutral-bg3"
          />
          <Check
            aria-hidden
            strokeWidth={ICON_STROKE_BOLD}
            className="pointer-events-none absolute inset-0 m-auto hidden size-3.5 text-primary-foreground peer-checked:block peer-indeterminate:hidden"
          />
          <Minus
            aria-hidden
            strokeWidth={ICON_STROKE_BOLD}
            className="pointer-events-none absolute inset-0 m-auto hidden size-3 text-primary-foreground peer-indeterminate:block"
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
