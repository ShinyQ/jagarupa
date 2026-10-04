import * as React from "react";

import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/**
 * Shared JagaRupa layout for empty, error, loading and disabled states: a
 * centered 56px rounded tile tinted by tone holding the icon, a Title3
 * heading, a muted Body description and an action slot. No illustrations.
 * Keeps every page state visually identical.
 */

export type StateTone =
  "brand" | "neutral" | "destructive" | "warning" | "success";
export type StateSize = "sm" | "default" | "lg";

const iconTone: Record<StateTone, string> = {
  brand: "bg-brand-subtle text-brand-subtle-foreground",
  neutral: "bg-neutral-bg3 text-neutral-fg2",
  destructive: "bg-status-danger-bg text-status-danger-fg",
  warning: "bg-status-warning-bg text-status-warning-fg",
  success: "bg-status-success-bg text-status-success-fg",
};

export type StateIconProps = {
  icon?: React.ElementType;
  tone?: StateTone;
  size?: StateSize;
  className?: string;
  /** Custom content rendered instead of `icon` (e.g. a spinner). */
  children?: React.ReactNode;
};

export function StateIcon({
  icon: Icon,
  tone = "brand",
  size = "default",
  className,
  children,
}: StateIconProps) {
  return (
    <div
      aria-hidden
      className={cn(
        "flex shrink-0 items-center justify-center",
        size === "sm" ? "size-10 rounded-md" : "size-14 rounded-2xl",
        iconTone[tone],
        className,
      )}
    >
      {children ??
        (Icon ? (
          <Icon
            strokeWidth={ICON_STROKE}
            className={size === "sm" ? "size-5" : "size-6"}
          />
        ) : null)}
    </div>
  );
}

export type StateShellProps = {
  icon?: React.ElementType;
  /** Overrides `icon` with custom visual content (e.g. a spinner). */
  visual?: React.ReactNode;
  tone?: StateTone;
  size?: StateSize;
  title?: React.ReactNode;
  description?: React.ReactNode;
  action?: React.ReactNode;
  className?: string;
  children?: React.ReactNode;
  role?: React.AriaRole;
  "aria-live"?: "polite" | "assertive" | "off";
};

export function StateShell({
  icon,
  visual,
  tone = "brand",
  size = "default",
  title,
  description,
  action,
  className,
  children,
  ...aria
}: StateShellProps) {
  const hasVisual = Boolean(icon || visual);
  return (
    <div
      {...aria}
      className={cn(
        "flex animate-fade-in flex-col items-center justify-center text-center",
        size === "sm"
          ? "px-4 py-8"
          : size === "lg"
            ? "px-6 py-24"
            : "px-6 py-16",
        className,
      )}
    >
      {hasVisual ? (
        <StateIcon icon={icon} tone={tone} size={size}>
          {visual}
        </StateIcon>
      ) : null}
      {title ? (
        <p
          className={cn(
            "text-neutral-fg1",
            size === "sm" ? "mt-3 text-subtitle" : "mt-4 text-title3",
          )}
        >
          {title}
        </p>
      ) : null}
      {description ? (
        <p
          className={cn(
            "mt-1.5 max-w-md text-balance text-neutral-fg3",
            size === "sm" ? "text-caption" : "text-body",
          )}
        >
          {description}
        </p>
      ) : null}
      {children}
      {action ? (
        <div className="mt-5 flex flex-wrap items-center justify-center gap-2">
          {action}
        </div>
      ) : null}
    </div>
  );
}
