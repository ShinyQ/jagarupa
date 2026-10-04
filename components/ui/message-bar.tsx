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
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/*
  JagaRupa MessageBar: inline status banner on the status tint with a 1px
  status line and 12px radius. The intent icon sits in a 28px tinted circle,
  followed by an optional bold title in the status ink, body text, an actions
  slot and a dismiss button. Intents: success teal, warning amber, error
  crimson, info a calm sand bar with a clay icon (no blue). For quiet
  page-level notices (demo data, read-only, disclaimers) prefer a NoticeChip
  in the PageHeader meta row.
*/

export type MessageBarIntent = "info" | "success" | "warning" | "error";

const intentStyles: Record<
  MessageBarIntent,
  { surface: string; icon: string; title: string; Icon: LucideIcon }
> = {
  info: {
    surface: "border-neutral-stroke2 bg-neutral-bg3",
    icon: "text-brand-foreground",
    title: "text-neutral-fg1",
    Icon: Info,
  },
  success: {
    surface: "border-status-success-border bg-status-success-bg",
    icon: "text-status-success-fg",
    title: "text-status-success-fg",
    Icon: CheckCircle2,
  },
  warning: {
    surface: "border-status-warning-border bg-status-warning-bg",
    icon: "text-status-warning-fg",
    title: "text-status-warning-fg",
    Icon: AlertTriangle,
  },
  error: {
    surface: "border-status-danger-border bg-status-danger-bg",
    icon: "text-status-danger-fg",
    title: "text-status-danger-fg",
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
          "flex w-full gap-3 rounded-md border px-3 py-2.5 text-body text-neutral-fg1",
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
              "flex size-7 shrink-0 items-center justify-center rounded-full bg-current/15 [&_svg]:size-4 [&_svg]:stroke-[1.75]",
              style.icon,
            )}
          >
            {icon ?? <style.Icon />}
          </span>
        )}
        <div
          className={cn(
            "min-w-0 flex-1",
            multiline ? "flex flex-col gap-0.5 pt-[3px]" : "py-0.5",
          )}
        >
          {title ? (
            <span
              className={cn(
                "font-semibold",
                style.title,
                !multiline && "mr-1.5",
              )}
            >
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
            className="-my-0.5 -mr-1 inline-flex size-8 shrink-0 items-center justify-center self-start rounded-sm text-neutral-fg2 focus-ring transition-colors duration-150 ease-jr hover:bg-neutral-fg1/8 hover:text-neutral-fg1 sm:self-center"
          >
            <X className="size-4" strokeWidth={ICON_STROKE} />
          </button>
        ) : null}
      </div>
    );
  },
);
MessageBar.displayName = "MessageBar";

export { MessageBar };
