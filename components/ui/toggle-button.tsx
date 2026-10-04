"use client";

import * as React from "react";

import { cn } from "@/lib/utils";

/*
  JagaRupa toggle button. Off: transparent with a sand fill on hover. On:
  clay-50 fill with clay text (selected list state). 44px tall, 12px radius.
*/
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
        "inline-flex h-11 items-center justify-center gap-2 rounded-md border border-transparent px-4 text-body font-semibold focus-ring transition-[color,background-color,border-color] duration-150 ease-jr disabled:pointer-events-none disabled:text-neutral-fg3/70 [&_svg]:size-[18px] [&_svg]:shrink-0 [&_svg]:stroke-[1.75]",
        pressed
          ? "bg-brand-subtle text-brand-subtle-foreground"
          : "bg-transparent text-neutral-fg2 hover:bg-subtle-hover hover:text-neutral-fg1 active:bg-subtle-pressed",
        className,
      )}
      {...props}
    />
  ),
);
ToggleButton.displayName = "ToggleButton";

export { ToggleButton };
