import * as React from "react";

import { cva } from "class-variance-authority";

import { cn } from "@/lib/utils";

/*
  Fluent 2 badge.

  appearance: filled | tint | outline | ghost
  color:      brand | success | warning | danger | informative | neutral | subtle
              | teal | purple | orange (categorical tones, e.g. roles/sources)
  shape:      rounded (4px, default) | circular | square
  size:       sm (16px) | default (20px) | lg (24px)

  Legacy `variant` names resolve to an appearance + color pair:
    default, brand -> tint brand      secondary, neutral -> tint neutral
    destructive    -> tint danger     outline            -> outline neutral
    success        -> tint success    warning            -> tint warning
    info           -> tint informative
    gradient       -> filled brand (DEPRECATED name)
  An explicit `appearance` or `color` overrides the variant mapping.
*/

export type BadgeAppearance = "filled" | "tint" | "outline" | "ghost";
export type BadgeColor =
  | "brand"
  | "success"
  | "warning"
  | "danger"
  | "informative"
  | "neutral"
  | "subtle"
  | "teal"
  | "purple"
  | "orange";
export type BadgeVariant =
  | "default"
  | "brand"
  | "secondary"
  | "neutral"
  | "destructive"
  | "outline"
  | "success"
  | "warning"
  | "info"
  | "gradient";
export type BadgeShape = "rounded" | "circular" | "square";
export type BadgeSize = "sm" | "default" | "lg";

const variantMap: Record<
  BadgeVariant,
  { appearance: BadgeAppearance; color: BadgeColor }
> = {
  default: { appearance: "tint", color: "brand" },
  brand: { appearance: "tint", color: "brand" },
  secondary: { appearance: "tint", color: "neutral" },
  neutral: { appearance: "tint", color: "neutral" },
  destructive: { appearance: "tint", color: "danger" },
  outline: { appearance: "outline", color: "neutral" },
  success: { appearance: "tint", color: "success" },
  warning: { appearance: "tint", color: "warning" },
  info: { appearance: "tint", color: "informative" },
  gradient: { appearance: "filled", color: "brand" },
};

const colorClasses: Record<BadgeAppearance, Record<BadgeColor, string>> = {
  filled: {
    brand: "border-transparent bg-primary text-primary-foreground",
    success: "border-transparent bg-success text-success-foreground",
    warning: "border-transparent bg-warning text-warning-foreground",
    danger: "border-transparent bg-destructive text-destructive-foreground",
    informative: "border-transparent bg-status-info-fg text-neutral-bg1",
    neutral: "border-transparent bg-neutral-fg2 text-neutral-bg1",
    subtle: "border-transparent bg-neutral-bg1 text-neutral-fg1",
    teal: "border-transparent bg-tone-teal-fg text-neutral-bg1",
    purple: "border-transparent bg-tone-purple-fg text-neutral-bg1",
    orange: "border-transparent bg-tone-orange-fg text-neutral-bg1",
  },
  tint: {
    brand:
      "border-status-info-border bg-brand-subtle text-brand-subtle-foreground",
    success:
      "border-status-success-border bg-status-success-bg text-status-success-fg",
    warning:
      "border-status-warning-border bg-status-warning-bg text-status-warning-fg",
    danger:
      "border-status-danger-border bg-status-danger-bg text-status-danger-fg",
    informative:
      "border-status-info-border bg-status-info-bg text-status-info-fg",
    neutral: "border-neutral-stroke2 bg-neutral-bg4 text-neutral-fg2",
    subtle: "border-neutral-stroke2 bg-neutral-bg1 text-neutral-fg2",
    teal: "border-tone-teal-accent/40 bg-tone-teal-bg text-tone-teal-fg",
    purple:
      "border-tone-purple-accent/40 bg-tone-purple-bg text-tone-purple-fg",
    orange:
      "border-tone-orange-accent/40 bg-tone-orange-bg text-tone-orange-fg",
  },
  outline: {
    brand: "border-current bg-transparent text-brand-foreground",
    success: "border-current bg-transparent text-status-success-fg",
    warning: "border-current bg-transparent text-status-warning-fg",
    danger: "border-current bg-transparent text-tone-red-fg",
    informative: "border-current bg-transparent text-status-info-fg",
    neutral: "border-neutral-stroke1 bg-transparent text-neutral-fg2",
    subtle: "border-neutral-stroke2 bg-transparent text-neutral-fg3",
    teal: "border-current bg-transparent text-tone-teal-fg",
    purple: "border-current bg-transparent text-tone-purple-fg",
    orange: "border-current bg-transparent text-tone-orange-fg",
  },
  ghost: {
    brand: "border-transparent bg-transparent text-brand-foreground",
    success: "border-transparent bg-transparent text-status-success-fg",
    warning: "border-transparent bg-transparent text-status-warning-fg",
    danger: "border-transparent bg-transparent text-tone-red-fg",
    informative: "border-transparent bg-transparent text-status-info-fg",
    neutral: "border-transparent bg-transparent text-neutral-fg2",
    subtle: "border-transparent bg-transparent text-neutral-fg3",
    teal: "border-transparent bg-transparent text-tone-teal-fg",
    purple: "border-transparent bg-transparent text-tone-purple-fg",
    orange: "border-transparent bg-transparent text-tone-orange-fg",
  },
};

const dotColors: Record<BadgeColor, string> = {
  brand: "bg-primary",
  success: "bg-success",
  warning: "bg-status-warning-fg",
  danger: "bg-status-danger-strong",
  informative: "bg-primary",
  neutral: "bg-neutral-fg3",
  subtle: "bg-neutral-fg3",
  teal: "bg-tone-teal-accent",
  purple: "bg-tone-purple-accent",
  orange: "bg-tone-orange-accent",
};

const badgeBase = cva(
  "inline-flex max-w-full shrink-0 items-center gap-1 whitespace-nowrap border font-semibold leading-none transition-colors duration-100 motion-reduce:transition-none focus-ring [&_svg]:size-3 [&_svg]:shrink-0 [&_svg]:stroke-[1.5]",
  {
    variants: {
      size: {
        default: "h-5 px-1.5 text-caption",
        sm: "h-4 px-1 text-2xs",
        lg: "h-6 px-2 text-caption [&_svg]:size-3.5",
      },
      shape: {
        rounded: "rounded-sm",
        circular: "rounded-full",
        square: "rounded-none",
      },
    },
    defaultVariants: { size: "default", shape: "rounded" },
  },
);

export type BadgeVariantOptions = {
  variant?: BadgeVariant | null;
  appearance?: BadgeAppearance | null;
  color?: BadgeColor | null;
  size?: BadgeSize | null;
  shape?: BadgeShape | null;
  className?: string;
};

function resolveBadge(opts: BadgeVariantOptions) {
  const mapped = variantMap[opts.variant ?? "default"];
  return {
    appearance: opts.appearance ?? mapped.appearance,
    color: opts.color ?? mapped.color,
  };
}

/** Class list for a badge. Accepts legacy `variant` or Fluent `appearance` + `color`. */
function badgeVariants(opts: BadgeVariantOptions = {}) {
  const { appearance, color } = resolveBadge(opts);
  return cn(
    badgeBase({ size: opts.size, shape: opts.shape }),
    colorClasses[appearance][color],
    opts.className,
  );
}

export interface BadgeProps
  extends
    Omit<React.HTMLAttributes<HTMLDivElement>, "color">,
    Omit<BadgeVariantOptions, "className"> {
  /** Renders a small leading status dot in the badge color. */
  dot?: boolean;
}

function Badge({
  className,
  variant,
  appearance,
  color,
  size,
  shape,
  dot = false,
  children,
  ...props
}: BadgeProps) {
  const resolved = resolveBadge({ variant, appearance, color });
  return (
    <div
      className={cn(
        badgeVariants({ variant, appearance, color, size, shape }),
        className,
      )}
      {...props}
    >
      {dot ? (
        <span
          aria-hidden
          className={cn(
            "size-1.5 shrink-0 rounded-full",
            resolved.appearance === "filled"
              ? "bg-current"
              : dotColors[resolved.color],
          )}
        />
      ) : null}
      {children}
    </div>
  );
}

export { Badge, badgeVariants };
