"use client";

import * as React from "react";

import { cn } from "@/lib/utils";

/** 44x44 icon target on the white seller and ops header. */
export const appBarButtonClass =
  "relative inline-flex size-11 shrink-0 items-center justify-center rounded-md text-foreground outline-hidden focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none hover:bg-subtle-hover active:bg-subtle-pressed data-[state=open]:bg-subtle-hover aria-expanded:bg-subtle-hover [&_svg]:size-5 [&_svg]:shrink-0";

/** 44x44 icon target on the espresso rail. */
export const railButtonClass =
  "relative inline-flex size-11 shrink-0 items-center justify-center rounded-md text-nav-fg outline-hidden focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none hover:bg-nav-hover-bg hover:text-nav-active-fg active:bg-nav-pressed-bg data-[state=open]:bg-nav-hover-bg aria-expanded:bg-nav-hover-bg [&_svg]:size-5 [&_svg]:shrink-0";

export type AppBarButtonProps =
  React.ButtonHTMLAttributes<HTMLButtonElement> & {
    /** `header` sits on the white header, `rail` on the espresso rail. */
    tone?: "header" | "rail";
  };

/** Transparent icon button used by header and rail actions (bell, theme). */
export const AppBarButton = React.forwardRef<
  HTMLButtonElement,
  AppBarButtonProps
>(function AppBarButton(
  { className, tone = "header", type = "button", ...props },
  ref,
) {
  return (
    <button
      ref={ref}
      type={type}
      className={cn(
        tone === "rail" ? railButtonClass : appBarButtonClass,
        className,
      )}
      {...props}
    />
  );
});
