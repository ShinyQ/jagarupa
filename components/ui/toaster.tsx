"use client";

import {
  AlertTriangle,
  CheckCircle2,
  Info,
  type LucideIcon,
  XCircle,
} from "lucide-react";

import {
  Toast,
  ToastClose,
  ToastDescription,
  ToastProvider,
  ToastTitle,
  ToastViewport,
} from "@/components/ui/toast";
import { useToast } from "@/lib/hooks/use-toast";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const intentIcon: Record<string, LucideIcon> = {
  default: Info,
  info: Info,
  success: CheckCircle2,
  warning: AlertTriangle,
  destructive: XCircle,
};

export function Toaster() {
  const { toasts } = useToast();

  return (
    <ToastProvider>
      {toasts.map(({ id, title, description, action, ...props }) => {
        const Icon = intentIcon[props.variant ?? "default"] ?? Info;
        return (
          <Toast key={id} {...props}>
            <div className="flex min-w-0 items-start gap-3">
              <span
                data-toast-icon=""
                aria-hidden
                className="flex size-7 shrink-0 items-center justify-center rounded-full bg-current/15"
              >
                <Icon strokeWidth={ICON_STROKE} className="size-4" />
              </span>
              <div className="grid min-w-0 gap-0.5">
                {title ? <ToastTitle>{title}</ToastTitle> : null}
                {description ? (
                  <ToastDescription>{description}</ToastDescription>
                ) : null}
              </div>
            </div>
            {action}
            <ToastClose />
          </Toast>
        );
      })}
      <ToastViewport />
    </ToastProvider>
  );
}
