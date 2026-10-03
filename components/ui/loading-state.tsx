import * as React from "react";

import { StateShell, type StateSize } from "@/components/ui/state-shell";

export type LoadingStateProps = {
  label?: string;
  className?: string;
  /** Optional secondary line under the label. */
  description?: React.ReactNode;
  /** Vertical density. Defaults to `default`. */
  size?: StateSize;
};

export function LoadingState({
  label = "Loading...",
  className,
  description,
  size = "default",
}: LoadingStateProps) {
  return (
    <StateShell
      role="status"
      aria-live="polite"
      tone="brand"
      size={size}
      visual={
        <span className="size-6 animate-spin rounded-full border-[2.5px] border-current/20 border-t-current motion-reduce:animate-none" />
      }
      description={
        <>
          <span className="text-body text-neutral-fg2">{label}</span>
          {description ? (
            <span className="mt-1 block">{description}</span>
          ) : null}
        </>
      }
      className={className}
    />
  );
}
