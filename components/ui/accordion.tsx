"use client";

import * as React from "react";

import { ChevronDown } from "lucide-react";

import { cn } from "@/lib/utils";

export type AccordionItem = {
  value: string;
  trigger: React.ReactNode;
  content: React.ReactNode;
};

export type AccordionProps = {
  items: AccordionItem[];
  type?: "single" | "multiple";
  defaultValue?: string[];
  className?: string;
};

export function Accordion({
  items,
  type = "single",
  defaultValue = [],
  className,
}: AccordionProps) {
  const [openItems, setOpenItems] = React.useState<string[]>(defaultValue);

  function toggle(value: string) {
    if (type === "single") {
      setOpenItems((prev) => (prev.includes(value) ? [] : [value]));
    } else {
      setOpenItems((prev) =>
        prev.includes(value)
          ? prev.filter((v) => v !== value)
          : [...prev, value],
      );
    }
  }

  return (
    <div
      className={cn(
        "divide-y divide-neutral-stroke2 overflow-hidden rounded-lg border border-neutral-stroke2 bg-card",
        className,
      )}
    >
      {items.map((item) => {
        const isOpen = openItems.includes(item.value);
        return (
          <div key={item.value}>
            <button
              type="button"
              onClick={() => toggle(item.value)}
              aria-expanded={isOpen}
              className="flex min-h-11 w-full items-center gap-2 px-3 py-2.5 text-left text-body font-semibold text-neutral-fg1 focus-ring transition-colors duration-100 ease-fluent hover:bg-subtle-hover"
            >
              <ChevronDown
                aria-hidden
                strokeWidth={1.5}
                className={cn(
                  "size-4 shrink-0 -rotate-90 text-neutral-fg2 transition-transform duration-150 ease-fluent",
                  isOpen && "rotate-0",
                )}
              />
              <span className="min-w-0 flex-1">{item.trigger}</span>
            </button>
            {isOpen ? (
              <div className="animate-fade-in px-3 pb-3 pl-9 text-body text-neutral-fg2">
                {item.content}
              </div>
            ) : null}
          </div>
        );
      })}
    </div>
  );
}
