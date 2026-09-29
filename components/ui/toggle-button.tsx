"use client";

import * as React from "react";

import { cn } from "@/lib/utils";

export type ToggleButtonProps =
  React.ButtonHTMLAttributes<HTMLButtonElement> & {
    pressed?: boolean;
    onPressedChange?: (pressed: boolean) => void;
  };

const ToggleButton = React.forwardRef<HTMLButtonElement, ToggleButtonProps>(
  ({ pressed = false, onPressedChange, className, ...props }, ref) => (
    <button
      ref={ref}
      type="button"
      role="switch"
      aria-checked={pressed}
      onClick={() => onPressedChange?.(!pressed)}
      className={cn(
        "inline-flex h-8 items-center justify-center gap-1.5 rounded-sm border px-3 text-body font-semibold focus-ring transition-[color,background-color,border-color] duration-100 ease-fluent disabled:pointer-events-none disabled:text-neutral-fg3/70 [&_svg]:size-4 [&_svg]:shrink-0 [&_svg]:stroke-[1.5]",
        pressed
          ? "border-primary bg-subtle-selected text-neutral-fg1 [&_svg]:text-brand-foreground"
          : "border-transparent bg-transparent text-neutral-fg2 hover:bg-subtle-hover hover:text-neutral-fg1 active:bg-subtle-pressed",
        className,
      )}
      {...props}
    />
  ),
);
ToggleButton.displayName = "ToggleButton";

export { ToggleButton };
