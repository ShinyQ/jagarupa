import type { ReactNode } from "react";

import { Check } from "lucide-react";

import { cn } from "@/lib/utils";
import { ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";

/** One numbered step card of the kit setup (Studio stepper grammar, spec 017). */
export function SetupStep({
  id,
  step,
  done = false,
  title,
  hint,
  aside,
  children,
}: {
  id: string;
  step: number;
  done?: boolean;
  title: string;
  hint?: ReactNode;
  aside?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section
      aria-labelledby={id}
      className="flex flex-col gap-4 rounded-lg border border-neutral-stroke2 bg-card p-4 text-card-foreground md:p-5"
    >
      <div className="flex items-start gap-3">
        <span
          aria-hidden
          className={cn(
            "flex size-8 shrink-0 items-center justify-center rounded-full font-display text-body font-bold tabular-nums",
            done
              ? "bg-primary text-primary-foreground"
              : "bg-neutral-bg3 text-neutral-fg2",
          )}
        >
          {done ? <Check strokeWidth={ICON_STROKE_BOLD} className="size-4" /> : step}
        </span>
        <div className="flex min-w-0 flex-1 flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
          <div className="min-w-0">
            <h2 id={id} className="text-title3 text-neutral-fg1">
              {title}
            </h2>
            {hint ? (
              <div className="mt-0.5 text-body text-neutral-fg2">{hint}</div>
            ) : null}
          </div>
          {aside}
        </div>
      </div>
      {children}
    </section>
  );
}
