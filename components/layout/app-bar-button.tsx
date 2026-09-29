"use client";

import * as React from "react";

import { cn } from "@/lib/utils";

/** Shared class list for 40x40 icon targets in the Fluent app bar. */
export const appBarButtonClass =
  "relative inline-flex size-10 shrink-0 items-center justify-center rounded-md text-appbar-fg outline-hidden focus-ring-appbar transition-colors duration-150 ease-fluent hover:bg-appbar-hover active:bg-appbar-pressed data-[state=open]:bg-appbar-hover aria-expanded:bg-appbar-hover [&_svg]:size-5 [&_svg]:shrink-0";

export type AppBarButtonProps = React.ButtonHTMLAttributes<HTMLButtonElement>;

/** Transparent icon button used by every app bar action (bell, gear, help). */
export const AppBarButton = React.forwardRef<
  HTMLButtonElement,
  AppBarButtonProps
>(function AppBarButton({ className, type = "button", ...props }, ref) {
  return (
    <button
      ref={ref}
      type={type}
      className={cn(appBarButtonClass, className)}
      {...props}
    />
  );
});
