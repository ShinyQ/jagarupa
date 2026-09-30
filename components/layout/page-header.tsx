import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

export type PageHeaderProps = {
  title: ReactNode;
  /** Secondary line under the title (text-body, neutral foreground 2). */
  description?: ReactNode;
  /** Title ramp: `sm` Title3, `md` Title2 (default), `lg` Title1. */
  size?: "sm" | "md" | "lg";
  /**
   * Legacy action slot. Rendered inside the command bar row when `commandBar`
   * is not provided, so older pages keep their buttons.
   */
  actions?: ReactNode;
  /**
   * Azure portal style command bar (for example a Toolbar with New, Refresh,
   * Export). Rendered full width under the title with a bottom hairline.
   */
  commandBar?: ReactNode;
  /** Quiet caption above the title. */
  eyebrow?: ReactNode;
  /** Leading 24px icon shown beside the title. */
  icon?: ReactNode;
  /** Extra content under the description (badges, meta, tabs). */
  meta?: ReactNode;
  /** Bottom hairline when there is no command bar. Defaults to true. */
  divider?: boolean;
  className?: string;
};

const titleSize = {
  sm: "text-title3",
  md: "text-title2",
  lg: "text-title1",
} as const;

export function PageHeader({
  title,
  description,
  size = "md",
  actions,
  commandBar,
  eyebrow,
  icon,
  meta,
  divider = true,
  className,
}: PageHeaderProps) {
  const bar = commandBar ?? actions;
  const showEyebrow =
    eyebrow !== undefined && eyebrow !== null && eyebrow !== false;

  return (
    <header
      className={cn(
        // Guarantee breathing room before the first content block; pages that
        // already set their own top margin keep an equivalent gap.
        "flex flex-col pt-4 md:pt-5 [&+*]:mt-5",
        !bar && divider && "pb-4 hairline-b",
        className,
      )}
    >
      {showEyebrow ? (
        <p className="mb-0.5 text-caption text-neutral-fg3">{eyebrow}</p>
      ) : null}

      <div className="flex min-w-0 items-start gap-3">
        {icon ? (
          <span
            aria-hidden
            className="flex h-8 shrink-0 items-center text-brand-foreground [&_svg]:size-6 [&_svg]:[stroke-width:1.5]"
          >
            {icon}
          </span>
        ) : null}
        <div className="min-w-0 flex-1">
          {/* Template string, not cn(): tailwind-merge would drop the color. */}
          <h1
            className={`text-balance break-words text-foreground ${titleSize[size]}`}
          >
            {title}
          </h1>
          {description ? (
            <p className="mt-1 max-w-3xl text-body text-pretty text-neutral-fg2">
              {description}
            </p>
          ) : null}
          {meta ? (
            <div className="mt-2 flex flex-wrap items-center gap-2">{meta}</div>
          ) : null}
        </div>
      </div>

      {bar ? (
        <div
          data-slot="page-command-bar"
          className={cn(
            "mt-4 flex min-h-11 min-w-0 flex-wrap items-center gap-1 py-1.5",
            divider && "hairline-b",
          )}
        >
          {bar}
        </div>
      ) : null}
    </header>
  );
}
