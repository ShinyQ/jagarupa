import * as React from "react";

import { AlertTriangle } from "lucide-react";

import { StateShell, type StateSize } from "@/components/ui/state-shell";

export type ErrorStateProps = {
  title?: React.ReactNode;
  description?: React.ReactNode;
  retry?: React.ReactNode;
  className?: string;
  /** Custom icon. Defaults to a warning triangle. */
  icon?: React.ElementType;
  /** Vertical density. Defaults to `default`. */
  size?: StateSize;
};

export function ErrorState({
  title = "Something went wrong",
  description = "An unexpected error occurred. Please try again.",
  retry,
  className,
  icon = AlertTriangle,
  size = "default",
}: ErrorStateProps) {
  return (
    <StateShell
      role="alert"
      icon={icon}
      tone="destructive"
      size={size}
      title={title}
      description={description}
      action={retry}
      className={className}
    />
  );
}
