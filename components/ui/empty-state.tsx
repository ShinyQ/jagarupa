import * as React from "react";

import { Inbox } from "lucide-react";

import {
  StateShell,
  type StateSize,
  type StateTone,
} from "@/components/ui/state-shell";

export type EmptyStateProps = {
  icon?: React.ElementType;
  title?: React.ReactNode;
  description?: React.ReactNode;
  action?: React.ReactNode;
  className?: string;
  /** Icon ring tone. Defaults to `brand`. */
  tone?: StateTone;
  /** Vertical density. Defaults to `default`. */
  size?: StateSize;
};

export function EmptyState({
  icon = Inbox,
  title = "No data",
  description = "There's nothing to show yet.",
  action,
  className,
  tone = "brand",
  size = "default",
}: EmptyStateProps) {
  return (
    <StateShell
      icon={icon}
      tone={tone}
      size={size}
      title={title}
      description={description}
      action={action}
      className={className}
    />
  );
}
