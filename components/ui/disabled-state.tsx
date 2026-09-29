import * as React from "react";

import { Lock } from "lucide-react";

import { StateShell, type StateSize } from "@/components/ui/state-shell";

export type DisabledStateProps = {
  title?: React.ReactNode;
  description?: React.ReactNode;
  className?: string;
  /** Optional action slot (e.g. a link to request access). */
  action?: React.ReactNode;
  /** Vertical density. Defaults to `default`. */
  size?: StateSize;
};

export function DisabledState({
  title = "Not available",
  description = "This feature is currently unavailable.",
  className,
  action,
  size = "default",
}: DisabledStateProps) {
  return (
    <StateShell
      icon={Lock}
      tone="neutral"
      size={size}
      title={title}
      description={description}
      action={action}
      className={className}
    />
  );
}
