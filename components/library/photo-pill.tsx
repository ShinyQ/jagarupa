import type { HTMLAttributes, ReactNode } from "react";

import { cn } from "@/lib/utils";

export type PhotoPillTone = "ok" | "review" | "blocked" | "info" | "neutral";

const DOT: Record<PhotoPillTone, string> = {
  ok: "bg-teal-500",
  review: "bg-status-warning-strong",
  blocked: "bg-crimson",
  info: "bg-status-info-fg",
  neutral: "bg-neutral-fg3",
};

const TEXT: Record<PhotoPillTone, string> = {
  ok: "text-status-success-fg",
  review: "text-status-warning-fg",
  blocked: "text-status-danger-fg",
  info: "text-status-info-fg",
  neutral: "text-neutral-fg1",
};

/**
 * Small solid pill that sits on top of a photo (bottom-left overlay). A solid
 * surface fill keeps the label readable on any photo without a gradient scrim;
 * the dot plus text carries the state, never color alone.
 */
export function PhotoPill({
  tone = "neutral",
  children,
  className,
  ...props
}: {
  tone?: PhotoPillTone;
  children: ReactNode;
  className?: string;
} & Omit<HTMLAttributes<HTMLSpanElement>, "children">) {
  return (
    <span
      className={cn(
        "inline-flex h-6 max-w-full items-center gap-1.5 truncate rounded-full bg-card px-2.5 text-caption font-semibold",
        TEXT[tone],
        className,
      )}
      {...props}
    >
      {tone !== "neutral" ? (
        <span
          aria-hidden
          className={cn("size-2 shrink-0 rounded-full", DOT[tone])}
        />
      ) : null}
      <span className="truncate">{children}</span>
    </span>
  );
}

/** Bottom-left stack for `PhotoPill`s on a photo tile (the parent is `relative`). */
export function PhotoPills({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "pointer-events-none absolute right-2 bottom-2 left-2 flex flex-wrap items-end gap-1",
        className,
      )}
    >
      {children}
    </span>
  );
}
