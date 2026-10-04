"use client";

import * as React from "react";

import { cn } from "@/lib/utils";

/*
  JagaRupa popover: solid popover surface, 1px strong line, 12px radius,
  pure flat. Opens below its trigger and closes on an outside click.
*/
export type PopoverProps = {
  trigger: React.ReactNode;
  children: React.ReactNode;
  align?: "start" | "center" | "end";
  className?: string;
};

export function Popover({
  trigger,
  children,
  align = "center",
  className,
}: PopoverProps) {
  const [open, setOpen] = React.useState(false);
  const ref = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    function handleClick(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node))
        setOpen(false);
    }
    document.addEventListener("mousedown", handleClick);
    return () => document.removeEventListener("mousedown", handleClick);
  }, []);

  return (
    <div ref={ref} className="relative inline-block">
      <div onClick={() => setOpen(!open)}>{trigger}</div>
      {open ? (
        <div
          className={cn(
            "absolute z-50 mt-1 min-w-48 rounded-md border border-border-strong bg-popover p-4 text-popover-foreground duration-150 ease-jr animate-in fade-in-0 slide-in-from-top-1",
            align === "start" && "left-0",
            align === "center" && "left-1/2 -translate-x-1/2",
            align === "end" && "right-0",
            className,
          )}
        >
          {children}
        </div>
      ) : null}
    </div>
  );
}
