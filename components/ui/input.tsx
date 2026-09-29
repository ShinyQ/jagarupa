import * as React from "react";

import { cn } from "@/lib/utils";

/*
  Fluent 2 input surface shared by every text-like control (input, textarea,
  select trigger, search, number, password, date, time, multi-select).
  32px, 4px radius, flat 1px input border that strengthens on hover and turns
  brand on focus, plus the outline-based keyboard focus ring. No shadows.
*/
export const inputSurfaceClassName =
  "rounded-sm border border-input bg-card text-body text-neutral-fg1 transition-[border-color,background-color] duration-100 ease-fluent placeholder:text-neutral-fg3 hover:border-border-strong";

/** Focus indicator for the element that receives focus. */
export const inputFocusClassName =
  "focus-visible:border-primary focus-ring aria-invalid:border-status-danger-strong";

/** Focus indicator for a wrapper that contains the focused element. */
export const inputFocusWithinClassName =
  "focus-within:border-primary has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-1 has-[:focus-visible]:outline-[hsl(var(--focus-stroke-inner))]";

export const inputDisabledClassName =
  "disabled:cursor-not-allowed disabled:border-neutral-stroke2 disabled:bg-neutral-bg3 disabled:text-neutral-fg3";

/** Complete Fluent input class list (surface + focus + disabled + 32px). */
export const inputClassName = cn(
  "flex h-8 w-full min-w-0 px-2.5 py-1 file:border-0 file:bg-transparent file:text-body file:font-semibold",
  inputSurfaceClassName,
  inputFocusClassName,
  inputDisabledClassName,
);

export type InputProps = React.InputHTMLAttributes<HTMLInputElement>;

const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({ className, type, ...props }, ref) => (
    <input
      type={type}
      className={cn(inputClassName, className)}
      ref={ref}
      {...props}
    />
  ),
);
Input.displayName = "Input";

export { Input };
