import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/*
  JagaRupa page header: Bricolage title (Title2 on mobile, Title1 from md),
  muted Body description, optional quiet eyebrow, leading icon and meta row.
  `actions` sit right-aligned beside the title (wrapping under it on narrow
  screens); `commandBar` renders as a full-width row under the title.
*/
export type PageHeaderProps = {
  title: ReactNode;
  /** Secondary line under the title (text-body, muted foreground). */
  description?: ReactNode;
  /** Title ramp: `sm` Title3, `md` Title2 on mobile and Title1 from md (default), `lg` Title1. */
  size?: "sm" | "md" | "lg";
  /**
   * Right-aligned actions beside the title. When `commandBar` is provided,
   * `actions` is ignored (legacy behaviour).
   */
  actions?: ReactNode;
  /**
   * Command bar (for example a Toolbar with New, Refresh, Export). Rendered
   * full width under the title with a bottom hairline.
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
  md: "text-title2 md:text-title1",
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
  const inlineActions = commandBar ? null : actions;
  const showEyebrow =
    eyebrow !== undefined && eyebrow !== null && eyebrow !== false;

  return (
    <header
      className={cn(
        // Guarantee breathing room before the first content block; pages that
        // already set their own top margin keep an equivalent gap.
        "flex flex-col [&+*]:mt-5 md:[&+*]:mt-6",
        !commandBar && divider && "pb-4 hairline-b",
        className,
      )}
    >
      {showEyebrow ? (
        <p className="mb-1 text-caption text-neutral-fg3">{eyebrow}</p>
      ) : null}

      <div className="flex min-w-0 flex-col gap-3 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
        <div className="flex min-w-0 flex-1 items-start gap-3">
          {icon ? (
            <span
              aria-hidden
              className="flex h-7 shrink-0 items-center text-brand-foreground md:h-9 [&_svg]:size-6 [&_svg]:[stroke-width:1.75]"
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
              <p className="mt-1 max-w-3xl text-body text-pretty text-neutral-fg3">
                {description}
              </p>
            ) : null}
            {meta ? (
              <div className="mt-2 flex flex-wrap items-center gap-2">
                {meta}
              </div>
            ) : null}
          </div>
        </div>
        {inlineActions ? (
          <div
            data-slot="page-actions"
            className="flex min-w-0 shrink-0 flex-wrap items-center gap-2 sm:justify-end"
          >
            {inlineActions}
          </div>
        ) : null}
      </div>

      {commandBar ? (
        <div
          data-slot="page-command-bar"
          className={cn(
            "mt-4 flex min-h-11 min-w-0 flex-wrap items-center gap-1 py-1.5",
            divider && "hairline-b",
          )}
        >
          {commandBar}
        </div>
      ) : null}
    </header>
  );
}
