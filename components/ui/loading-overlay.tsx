import * as React from "react";

import { cn } from "@/lib/utils";

import { LoadingSpinner } from "./loading-spinner";

export type LoadingOverlayProps = {
  visible: boolean;
  label?: string;
  className?: string;
};

export function LoadingOverlay({
  visible,
  label,
  className,
}: LoadingOverlayProps) {
  if (!visible) return null;
  return (
    <div
      className={cn(
        "absolute inset-0 z-40 flex animate-fade-in flex-col items-center justify-center gap-3 bg-neutral-bg1/80",
        className,
      )}
    >
      <LoadingSpinner size="lg" />
      {label ? <p className="text-body text-neutral-fg2">{label}</p> : null}
    </div>
  );
}
