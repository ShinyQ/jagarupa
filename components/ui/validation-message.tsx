import * as React from "react";

import { AlertCircle, CheckCircle2 } from "lucide-react";

import { cn } from "@/lib/utils";

/*
  JagaRupa inline validation: caption text with a lucide icon, crimson for
  errors and teal for success.
*/
export type ValidationMessageProps = {
  type?: "error" | "success";
  message: string;
  className?: string;
};

export function ValidationMessage({
  type = "error",
  message,
  className,
}: ValidationMessageProps) {
  return (
    <p
      role="alert"
      className={cn(
        "mt-1.5 flex items-center gap-1.5 text-caption font-medium",
        type === "error" ? "text-status-danger-fg" : "text-status-success-fg",
        className,
      )}
    >
      {type === "error" ? (
        <AlertCircle className="size-4 shrink-0" strokeWidth={1.75} />
      ) : (
        <CheckCircle2 className="size-4 shrink-0" strokeWidth={1.75} />
      )}
      {message}
    </p>
  );
}
