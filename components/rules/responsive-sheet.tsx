"use client";

import type { ReactNode } from "react";

import * as DialogPrimitive from "@radix-ui/react-dialog";
import { X } from "lucide-react";

import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/**
 * Bottom sheet on phones (the PWA), centered dialog from `md` up. Pure flat:
 * solid surface, 1px strong border, `bg-scrim` backdrop, no shadow or blur.
 */
export function ResponsiveSheet({
  open,
  onOpenChange,
  title,
  description,
  headerExtra,
  footer,
  closeLabel,
  size = "md",
  children,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: ReactNode;
  description?: ReactNode;
  headerExtra?: ReactNode;
  footer?: ReactNode;
  closeLabel: string;
  size?: "md" | "lg";
  children: ReactNode;
}) {
  return (
    <DialogPrimitive.Root open={open} onOpenChange={onOpenChange}>
      <DialogPrimitive.Portal>
        <DialogPrimitive.Overlay className="fixed inset-0 z-50 bg-scrim duration-200 ease-jr data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=open]:animate-in data-[state=open]:fade-in-0" />
        <DialogPrimitive.Content
          className={cn(
            "fixed inset-x-0 bottom-0 z-50 flex max-h-[90dvh] flex-col rounded-t-2xl border border-b-0 border-border-strong bg-popover text-popover-foreground duration-200 ease-jr outline-none data-[state=closed]:animate-out data-[state=closed]:slide-out-to-bottom data-[state=open]:animate-in data-[state=open]:slide-in-from-bottom",
            "md:inset-x-auto md:top-1/2 md:bottom-auto md:left-1/2 md:max-h-[calc(100dvh-4rem)] md:w-[calc(100%-2rem)] md:-translate-x-1/2 md:-translate-y-1/2 md:rounded-2xl md:border-b md:data-[state=closed]:fade-out-0 md:data-[state=closed]:slide-out-to-bottom-0 md:data-[state=open]:fade-in-0 md:data-[state=open]:slide-in-from-bottom-0 dark:border-neutral-stroke2",
            size === "lg" ? "md:max-w-[680px]" : "md:max-w-[520px]",
          )}
        >
          <div
            aria-hidden
            className="mx-auto mt-2 h-1 w-10 shrink-0 rounded-full bg-neutral-stroke1 md:hidden"
          />
          <div className="flex shrink-0 items-start gap-2 px-4 pt-3 pb-2 md:px-6 md:pt-5">
            <div className="flex min-w-0 flex-1 flex-col gap-1">
              <DialogPrimitive.Title className="text-title3 text-neutral-fg1">
                {title}
              </DialogPrimitive.Title>
              {description ? (
                <DialogPrimitive.Description className="text-body text-neutral-fg2">
                  {description}
                </DialogPrimitive.Description>
              ) : (
                <DialogPrimitive.Description className="sr-only">
                  {title}
                </DialogPrimitive.Description>
              )}
              {headerExtra}
            </div>
            <DialogPrimitive.Close
              aria-label={closeLabel}
              className="-mr-1 inline-flex size-11 shrink-0 items-center justify-center rounded-md text-neutral-fg2 focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover hover:text-neutral-fg1 active:bg-subtle-pressed motion-reduce:transition-none"
            >
              <X className="size-5" strokeWidth={ICON_STROKE} />
            </DialogPrimitive.Close>
          </div>
          <div className="min-h-0 flex-1 overflow-y-auto px-4 py-2 md:px-6">
            {children}
          </div>
          {footer ? (
            <div className="flex shrink-0 flex-wrap items-center justify-end gap-2 border-t border-neutral-stroke2 px-4 pt-3 pb-[max(1rem,env(safe-area-inset-bottom))] md:px-6 md:pb-5">
              {footer}
            </div>
          ) : null}
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  );
}
