"use client";

import * as React from "react";

import { ChevronDown } from "lucide-react";

import { cn } from "@/lib/utils";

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
        className="inline-flex h-8 items-center gap-1.5 rounded-l-sm bg-primary px-3 text-body font-semibold text-primary-foreground focus-ring transition-colors duration-100 ease-fluent hover:bg-primary-hover active:bg-primary-pressed disabled:pointer-events-none disabled:bg-neutral-bg3 disabled:text-neutral-fg3/70 [&_svg]:size-4 [&_svg]:stroke-[1.5]"
      >
        {children}
      </button>
      <button
        type="button"
        disabled={disabled}
        onClick={() => setOpen(!open)}
        className="inline-flex h-8 items-center rounded-r-sm border-l border-primary-foreground/30 bg-primary px-1.5 text-primary-foreground focus-ring transition-colors duration-100 ease-fluent hover:bg-primary-hover active:bg-primary-pressed disabled:pointer-events-none disabled:bg-neutral-bg3 disabled:text-neutral-fg3/70"
        aria-label="More options"
      >
        <ChevronDown className="size-4" strokeWidth={1.5} />
      </button>
      {open ? (
        <div className="absolute top-full right-0 z-50 mt-1 min-w-32 overflow-hidden rounded-md border border-border-strong bg-popover p-1 text-popover-foreground duration-150 animate-in fade-in-0">
          {menuItems.map((item, i) => (
            <button
              key={i}
              type="button"
              disabled={item.disabled}
              onClick={() => {
                item.onClick();
                setOpen(false);
              }}
              className="flex w-full items-center gap-2 rounded-sm px-2 py-1.5 text-body text-neutral-fg1 transition-colors duration-100 hover:bg-subtle-hover active:bg-subtle-pressed disabled:pointer-events-none disabled:text-neutral-fg3/70"
            >
              {item.label}
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}
