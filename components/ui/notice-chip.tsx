import * as React from "react";

import { AlertTriangle, Info, type LucideIcon } from "lucide-react";

import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/*
  JagaRupa notice chip: a small pill with an icon for quiet page-level
  notices (demo data, read-only mode, "advice, not legal clearance"). Put it
  in `PageHeader meta` instead of a full-width MessageBar. Tones:
    neutral  sand fill, muted ink (default; demo and read-only notices)
    info     white with a hairline and a clay icon (helpful context)
    warning  amber tint (something limits the page, with a fix elsewhere)
  For errors or anything that needs an action, use MessageBar.
*/
export type NoticeChipTone = "neutral" | "info" | "warning";

const toneStyles: Record<
  NoticeChipTone,
  { surface: string; icon: string; Icon: LucideIcon }
> = {
  neutral: {
    surface: "border-transparent bg-neutral-bg3 text-neutral-fg2",
    icon: "text-neutral-fg3",
    Icon: Info,
  },
  info: {
    surface: "border-neutral-stroke2 bg-card text-neutral-fg2",
    icon: "text-brand-foreground",
    Icon: Info,
  },
  warning: {
    surface:
      "border-transparent bg-status-warning-bg text-status-warning-fg",
    icon: "text-status-warning-fg",
    Icon: AlertTriangle,
  },
};

export interface NoticeChipProps extends React.HTMLAttributes<HTMLSpanElement> {
  tone?: NoticeChipTone;
  /** Custom icon (a Lucide component), or `false` to hide it. */
  icon?: LucideIcon | false;
}

const NoticeChip = React.forwardRef<HTMLSpanElement, NoticeChipProps>(
  ({ tone = "neutral", icon, className, children, ...props }, ref) => {
    const style = toneStyles[tone];
    const Icon = icon === false ? null : (icon ?? style.Icon);
    return (
      <span
        ref={ref}
        data-slot="notice-chip"
        data-tone={tone}
        className={cn(
          "inline-flex min-h-7 max-w-full items-center gap-1.5 rounded-full border px-3 py-1 text-caption font-semibold",
          style.surface,
          className,
        )}
        {...props}
      >
        {Icon ? (
          <Icon
            aria-hidden
            strokeWidth={ICON_STROKE}
            className={cn("size-3.5 shrink-0", style.icon)}
          />
        ) : null}
        <span className="min-w-0">{children}</span>
      </span>
    );
  },
);
NoticeChip.displayName = "NoticeChip";

export { NoticeChip };
