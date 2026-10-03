import type { ReactNode } from "react";

import Link from "next/link";

import { cn } from "@/lib/utils";

export type SectionHeaderProps = {
  title: ReactNode;
  description?: ReactNode;
  /** Trailing slot, typically a "View all" link or a small button. */
  actions?: ReactNode;
  /** Renders a brand "View all" style link in the trailing slot. */
  linkHref?: string;
  /** Label for `linkHref`. Defaults to "View all". */
  linkLabel?: ReactNode;
  /** Accepted for compatibility; rendered as a quiet caption above the title. */
  eyebrow?: ReactNode;
  /** Leading 20px icon shown beside the title. */
  icon?: ReactNode;
  /** Heading level. Defaults to h2. */
  as?: "h2" | "h3";
  /** `sm` Subtitle (card headers), `md` Title3 (page sections, default). */
  size?: "sm" | "md";
  className?: string;
};

/**
 * JagaRupa section heading: Bricolage Title3 (or Subtitle for `sm`), muted
 * description, trailing actions or a clay "View all" link.
 */
export function SectionHeader({
  title,
  description,
  actions,
  linkHref,
  linkLabel = "View all",
  eyebrow,
  icon,
  as: Heading = "h2",
  size = "md",
  className,
}: SectionHeaderProps) {
  return (
    <div
      className={cn(
        "flex items-start justify-between gap-4",
        size === "md" ? "pb-3" : "pb-2",
        className,
      )}
    >
      <div className="flex min-w-0 items-start gap-2">
        {icon ? (
          <span
            aria-hidden
            className={cn(
              "flex shrink-0 items-center text-neutral-fg2 [&_svg]:[stroke-width:1.5]",
              size === "md" ? "h-7 [&_svg]:size-5" : "h-[22px] [&_svg]:size-4",
            )}
          >
            {icon}
          </span>
        ) : null}
        <div className="min-w-0">
          {eyebrow ? (
            <p className="text-caption text-neutral-fg3">{eyebrow}</p>
          ) : null}
          <Heading
            className={`text-foreground ${size === "md" ? "text-title3" : "text-subtitle"}`}
          >
            {title}
          </Heading>
          {description ? (
            <p className="mt-0.5 text-body text-neutral-fg3">{description}</p>
          ) : null}
        </div>
      </div>
      {actions || linkHref ? (
        <div className="flex shrink-0 items-center gap-2 text-body">
          {actions}
          {linkHref ? (
            <Link
              href={linkHref}
              className="-my-2.5 inline-flex min-h-11 items-center rounded-sm text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline md:my-0 md:min-h-0"
            >
              {linkLabel}
            </Link>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
