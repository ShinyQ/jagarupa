import type { ElementType, ReactNode } from "react";

import { Inbox } from "lucide-react";

import { Button } from "@/components/ui/button";
import { StateShell, type StateTone } from "@/components/ui/state-shell";
import { cn } from "@/lib/utils";

export function DataTableEmptyState({
  title = "No data",
  description = "Try adjusting filters or create a new item.",
  action,
  className,
  icon = Inbox,
  tone = "brand",
  secondaryAction,
}: {
  title?: string;
  description?: string;
  action?: { label: string; onClick?: () => void; href?: string };
  className?: string;
  /** Custom icon. Defaults to an inbox. */
  icon?: ElementType;
  /** Icon tone. Defaults to `brand`. */
  tone?: StateTone;
  /** Extra action node rendered next to `action` (e.g. an outline button). */
  secondaryAction?: ReactNode;
}) {
  let actionNode: ReactNode = null;
  if (action?.href) {
    actionNode = (
      <Button asChild variant="primary">
        <a href={action.href}>{action.label}</a>
      </Button>
    );
  } else if (action?.onClick) {
    actionNode = (
      <Button variant="primary" type="button" onClick={action.onClick}>
        {action.label}
      </Button>
    );
  }

  return (
    <StateShell
      icon={icon}
      tone={tone}
      title={title}
      description={description}
      action={
        actionNode || secondaryAction ? (
          <>
            {secondaryAction}
            {actionNode}
          </>
        ) : null
      }
      className={cn("py-16", className)}
    />
  );
}
