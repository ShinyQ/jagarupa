import * as React from "react";

import { AlertCircle, CheckCircle2 } from "lucide-react";

import { cn } from "@/lib/utils";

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
        "mt-1 flex items-center gap-1 text-caption",
        type === "error" ? "text-status-danger-fg" : "text-status-success-fg",
        className,
      )}
    >
      {type === "error" ? (
        <AlertCircle className="size-3.5 shrink-0" strokeWidth={1.5} />
      ) : (
        <CheckCircle2 className="size-3.5 shrink-0" strokeWidth={1.5} />
      )}
      {message}
    </p>
  );
}
