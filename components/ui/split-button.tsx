"use client";

import * as React from "react";

import { ChevronDown } from "lucide-react";

import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/*
  JagaRupa split button: clay primary action plus a chevron that opens a flat
  menu (surface + 1px strong line, no shadow). 44px tall, 12px radius.
*/
export type SplitButtonProps = {
  children: React.ReactNode;
  menuItems: { label: string; onClick: () => void; disabled?: boolean }[];
  onClick?: () => void;
  disabled?: boolean;
  className?: string;
};

export function SplitButton({
  children,
  menuItems,
  onClick,
  disabled,
  className,
}: SplitButtonProps) {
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
    <div ref={ref} className={cn("relative inline-flex", className)}>
      <button
        type="button"
        disabled={disabled}
        onClick={onClick}
        className="inline-flex h-11 items-center gap-2 rounded-l-md bg-primary px-4 text-body font-semibold text-primary-foreground focus-ring transition-colors duration-150 ease-jr hover:bg-primary-hover active:bg-primary-pressed disabled:pointer-events-none disabled:bg-neutral-bg3 disabled:text-neutral-fg3/70 [&_svg]:size-[18px] [&_svg]:stroke-[1.75]"
      >
        {children}
      </button>
      <button
        type="button"
        disabled={disabled}
        onClick={() => setOpen(!open)}
        className="inline-flex h-11 min-w-11 items-center justify-center rounded-r-md border-l border-primary-foreground/30 bg-primary px-2 text-primary-foreground focus-ring transition-colors duration-150 ease-jr hover:bg-primary-hover active:bg-primary-pressed disabled:pointer-events-none disabled:bg-neutral-bg3 disabled:text-neutral-fg3/70"
        aria-label="More options"
      >
        <ChevronDown className="size-[18px]" strokeWidth={ICON_STROKE} />
      </button>
      {open ? (
        <div className="absolute top-full right-0 z-50 mt-1 min-w-40 overflow-hidden rounded-md border border-border-strong bg-popover p-1 text-popover-foreground duration-150 ease-jr animate-in fade-in-0">
          {menuItems.map((item, i) => (
            <button
              key={i}
              type="button"
              disabled={item.disabled}
              onClick={() => {
                item.onClick();
                setOpen(false);
              }}
              className="flex min-h-11 w-full items-center gap-2 rounded-sm px-3 text-body text-neutral-fg1 focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed disabled:pointer-events-none disabled:text-neutral-fg3/70"
            >
              {item.label}
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}
