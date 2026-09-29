"use client";

import * as React from "react";

import { cn } from "@/lib/utils";

export type RadioOption = {
  value: string;
  label: string;
  disabled?: boolean;
};

export type RadioGroupProps = {
  name: string;
  options: RadioOption[];
  value?: string;
  onChange?: (value: string) => void;
  orientation?: "horizontal" | "vertical";
  className?: string;
};

export function RadioGroup({
  name,
  options,
  value,
  onChange,
  orientation = "vertical",
  className,
}: RadioGroupProps) {
  return (
    <div
      role="radiogroup"
      className={cn(
        "flex gap-3",
        orientation === "vertical" ? "flex-col" : "flex-row flex-wrap",
        className,
      )}
    >
      {options.map((opt) => {
        const id = `${name}-${opt.value}`;
        return (
          <label
            key={opt.value}
            htmlFor={id}
            className={cn(
              "inline-flex cursor-pointer items-center gap-2 text-body",
              opt.disabled && "cursor-not-allowed text-neutral-fg3",
            )}
          >
            <span className="relative inline-flex size-4 shrink-0">
              <input
                id={id}
                type="radio"
                name={name}
                value={opt.value}
                checked={value === opt.value}
                disabled={opt.disabled}
                onChange={() => onChange?.(opt.value)}
                className="peer sr-only"
              />
              <span
                aria-hidden
                className="absolute inset-0 rounded-full border border-neutral-fg3 bg-card transition-colors duration-100 ease-fluent peer-checked:border-primary peer-hover:border-neutral-fg2 peer-checked:peer-hover:border-primary-hover peer-focus-visible:outline-2 peer-focus-visible:outline-offset-1 peer-focus-visible:outline-[hsl(var(--focus-stroke-inner))] peer-disabled:border-neutral-stroke1"
              />
              <span
                aria-hidden
                className="absolute inset-0 m-auto size-2.5 scale-50 rounded-full bg-primary opacity-0 transition-[opacity,transform] duration-100 ease-fluent peer-checked:scale-100 peer-checked:opacity-100 peer-disabled:bg-neutral-fg3"
              />
            </span>
            <span className="text-neutral-fg1">{opt.label}</span>
          </label>
        );
      })}
    </div>
  );
}
