import * as React from "react";

import {
  AlertTriangle,
  CheckCircle2,
  Info,
  type LucideIcon,
  X,
  XCircle,
} from "lucide-react";

import { cn } from "@/lib/utils";

/*
  Fluent 2 MessageBar: inline status banner with an intent icon, optional
  bold title, body text, an actions slot and a dismiss button.
*/

export type MessageBarIntent = "info" | "success" | "warning" | "error";

const intentStyles: Record<
  MessageBarIntent,
  { surface: string; icon: string; Icon: LucideIcon }
> = {
  info: {
    surface: "border-status-info-border bg-status-info-bg",
    icon: "text-brand-foreground",
    Icon: Info,
  },
  success: {
    surface: "border-status-success-border bg-status-success-bg",
    icon: "text-status-success-fg",
    Icon: CheckCircle2,
  },
  warning: {
    surface: "border-status-warning-border bg-status-warning-bg",
    icon: "text-status-warning-fg",
    Icon: AlertTriangle,
  },
  error: {
    surface: "border-status-danger-border bg-status-danger-bg",
    icon: "text-status-danger-fg",
    Icon: XCircle,
  },
};

export interface MessageBarProps extends Omit<
  React.HTMLAttributes<HTMLDivElement>,
  "title"
> {
  intent?: MessageBarIntent;
  /** Bold lead-in text rendered before the body. */
  title?: React.ReactNode;
  /** Custom icon node, or `false` to hide the intent icon. */
  icon?: React.ReactNode | false;
  /** Action buttons (use `Button size="sm" variant="outline"` or links). */
  actions?: React.ReactNode;
  /** Shows a dismiss button when provided. */
  onDismiss?: () => void;
  dismissLabel?: string;
  /** `singleline` keeps title, body and actions on one row (wraps on small screens). */
  layout?: "singleline" | "multiline";
}

const MessageBar = React.forwardRef<HTMLDivElement, MessageBarProps>(
  (
    {
      intent = "info",
      title,
      icon,
      actions,
      onDismiss,
      dismissLabel = "Dismiss",
      layout = "singleline",
      className,
      children,
      role,
      ...props
    },
    ref,
  ) => {
    const style = intentStyles[intent];
    const multiline = layout === "multiline";
    return (
      <div
        ref={ref}
        role={
          role ??
          (intent === "error" || intent === "warning" ? "alert" : "status")
        }
        data-intent={intent}
        className={cn(
          "flex w-full gap-2 rounded-sm border px-3 py-2 text-body text-neutral-fg1",
          multiline ? "items-start" : "flex-wrap items-center sm:flex-nowrap",
          style.surface,
          className,
        )}
        {...props}
      >
        {icon === false ? null : (
          <span
            aria-hidden
            className={cn(
              "flex shrink-0 [&_svg]:size-4 [&_svg]:stroke-[1.5]",
              multiline && "pt-0.5",
              style.icon,
            )}
          >
            {icon ?? <style.Icon />}
          </span>
        )}
        <div
          className={cn(
            "min-w-0 flex-1",
            multiline ? "flex flex-col gap-0.5" : "py-0.5",
          )}
        >
          {title ? (
            <span className={cn("font-semibold", !multiline && "mr-1.5")}>
              {title}
            </span>
          ) : null}
          {children ? (
            multiline ? (
              <div className="text-neutral-fg1">{children}</div>
            ) : (
              <span className="text-neutral-fg1">{children}</span>
            )
          ) : null}
          {multiline && actions ? (
            <div className="mt-2 flex flex-wrap items-center gap-2">
              {actions}
            </div>
          ) : null}
        </div>
        {!multiline && actions ? (
          <div className="flex shrink-0 flex-wrap items-center gap-2">
            {actions}
          </div>
        ) : null}
        {onDismiss ? (
          <button
            type="button"
            onClick={onDismiss}
            aria-label={dismissLabel}
            className="-my-1 -mr-1.5 inline-flex size-6 shrink-0 items-center justify-center self-start rounded-sm text-neutral-fg2 focus-ring transition-colors duration-100 hover:bg-subtle-hover hover:text-neutral-fg1 sm:self-center"
          >
            <X className="size-4" strokeWidth={1.5} />
          </button>
        ) : null}
      </div>
    );
  },
);
MessageBar.displayName = "MessageBar";

export { MessageBar };
