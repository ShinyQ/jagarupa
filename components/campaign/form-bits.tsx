"use client";

import { type ReactNode, useId } from "react";

import { useTranslations } from "next-intl";

import { ValidationMessage } from "@/components/ui/validation-message";
import { cn } from "@/lib/utils";

/**
 * `focus-ring` for a wrapper whose visually hidden native input receives the
 * focus (radio and checkbox cards, chips): the same 2px outline with a 1px gap,
 * drawn when the inner input is keyboard focused (CHK017).
 */
export const FOCUS_RING_WITHIN =
  "has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-1 has-[:focus-visible]:outline-[hsl(var(--focus-stroke-inner))]";

/** Card-like section of the brief form with a heading and optional hint. */
export function FormSection({
  title,
  hint,
  children,
  className,
  headingLevel = 2,
  ...rest
}: {
  title: string;
  hint?: string;
  children: ReactNode;
  className?: string;
  /** `3` inside a page that already has a step heading (017 Studio wizard). */
  headingLevel?: 2 | 3;
  "data-brief-field"?: string;
}) {
  const id = useId();
  const Heading = headingLevel === 3 ? "h3" : "h2";
  return (
    <section
      aria-labelledby={id}
      className={cn("flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4", className)}
      {...rest}
    >
      <div className="flex flex-col gap-0.5">
        <Heading id={id} className="text-subtitle font-semibold text-neutral-fg1">
          {title}
        </Heading>
        {hint ? <p className="text-caption text-neutral-fg3">{hint}</p> : null}
      </div>
      {children}
    </section>
  );
}

/** Label with the required or optional marker, hint and field error. */
export function FieldShell({
  htmlFor,
  label,
  hint,
  error,
  required = false,
  counter,
  children,
}: {
  htmlFor?: string;
  label: string;
  hint?: string;
  error?: string | null;
  required?: boolean;
  counter?: string;
  children: ReactNode;
}) {
  const t = useTranslations("studio");
  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-baseline gap-2">
        <label htmlFor={htmlFor} className="text-body font-semibold text-neutral-fg1">
          {label}
        </label>
        <span className="text-caption text-neutral-fg3">
          {required ? t("required") : t("optional")}
        </span>
        {counter ? (
          <span className="ml-auto font-mono text-caption text-neutral-fg3 tabular-nums">
            {counter}
          </span>
        ) : null}
      </div>
      {hint ? <p className="text-caption text-neutral-fg3">{hint}</p> : null}
      {children}
      {error ? <ValidationMessage message={error} /> : null}
    </div>
  );
}

export type Choice = { value: string; label: string; disabled?: boolean };

/** Single-choice pills (radio semantics): full radius, 40px tall chips. */
export function ChoiceChips({
  name,
  label,
  choices,
  value,
  onChange,
  disabled = false,
}: {
  name: string;
  label: string;
  choices: Choice[];
  value: string | null;
  onChange: (value: string) => void;
  disabled?: boolean;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="flex flex-wrap gap-2">
      {choices.map((choice) => {
        const checked = value === choice.value;
        return (
          <label
            key={choice.value}
            className={cn(
              "inline-flex min-h-11 cursor-pointer items-center rounded-full border px-4 text-body transition-colors duration-150 ease-jr motion-reduce:transition-none",
              FOCUS_RING_WITHIN,
              checked
                ? "border-primary bg-brand-subtle font-semibold text-brand-subtle-foreground"
                : "border-neutral-stroke1 bg-card text-neutral-fg1 hover:bg-subtle-hover active:bg-subtle-pressed",
              (disabled || choice.disabled) && "cursor-not-allowed text-neutral-fg3",
            )}
          >
            <input
              type="radio"
              className="sr-only"
              name={name}
              value={choice.value}
              checked={checked}
              disabled={disabled || choice.disabled}
              onChange={() => onChange(choice.value)}
            />
            {choice.label}
          </label>
        );
      })}
    </div>
  );
}
