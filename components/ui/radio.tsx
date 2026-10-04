"use client";

import * as React from "react";

import { cn } from "@/lib/utils";

/*
  JagaRupa radio group: 20px circles with a 1px input border; checked shows a
  2px clay ring and a clay dot. The hit area extends to 44px without changing
  layout.
*/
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
              "inline-flex cursor-pointer items-center gap-2.5 text-body",
              opt.disabled && "cursor-not-allowed text-neutral-fg3",
            )}
          >
            <span className="relative inline-flex size-5 shrink-0 before:absolute before:-inset-3 before:content-['']">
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
                className="absolute inset-0 rounded-full border border-input bg-card transition-colors duration-150 ease-jr peer-checked:border-2 peer-checked:border-primary peer-hover:border-neutral-fg3 peer-checked:peer-hover:border-primary-hover peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-[hsl(var(--focus-stroke-inner))] peer-disabled:border-neutral-stroke2 peer-disabled:bg-neutral-bg3"
              />
              <span
                aria-hidden
                className="absolute inset-0 m-auto size-2.5 scale-50 rounded-full bg-primary opacity-0 transition-[opacity,transform] duration-150 ease-jr peer-checked:scale-100 peer-checked:opacity-100 peer-disabled:bg-neutral-fg3"
              />
            </span>
            <span className="text-neutral-fg1">{opt.label}</span>
          </label>
        );
      })}
    </div>
  );
}
