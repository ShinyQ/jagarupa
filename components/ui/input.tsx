import * as React from "react";

import { cn } from "@/lib/utils";

/*
  JagaRupa input surface shared by every text-like control (input, textarea,
  select trigger, search, number, password, date, time, multi-select).
  44px tall, 12px radius, white surface with a 1px warm grey input border that
  darkens on hover and turns clay on focus, plus the outline-based keyboard
  focus ring (2px clay, 2px offset). Invalid fields use the crimson border.
  Pure flat, no shadows.
*/
export const inputSurfaceClassName =
  "rounded-md border border-input bg-card text-body text-neutral-fg1 transition-[border-color,background-color] duration-150 ease-jr placeholder:text-neutral-fg3 hover:border-neutral-fg3";

/** Focus indicator for the element that receives focus. */
export const inputFocusClassName =
  "focus-visible:border-primary focus-ring aria-invalid:border-destructive";

/** Focus indicator for a wrapper that contains the focused element. */
export const inputFocusWithinClassName =
  "focus-within:border-primary has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-[hsl(var(--focus-stroke-inner))] has-[[aria-invalid=true]]:border-destructive";

export const inputDisabledClassName =
  "disabled:cursor-not-allowed disabled:border-neutral-stroke2 disabled:bg-neutral-bg3 disabled:text-neutral-fg3";

/** Complete input class list (surface + focus + disabled + 44px). */
export const inputClassName = cn(
  "flex h-11 w-full min-w-0 px-3 py-2 file:border-0 file:bg-transparent file:text-body file:font-semibold",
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
