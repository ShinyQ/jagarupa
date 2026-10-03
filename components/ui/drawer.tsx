"use client";

import * as React from "react";

import * as DialogPrimitive from "@radix-ui/react-dialog";
import { cva, type VariantProps } from "class-variance-authority";
import { X } from "lucide-react";

import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/*
  JagaRupa drawer (Radix Dialog). From `sm` up it slides in from the right
  (default) or left as a white panel with a 1px strong line and 20px inner
  corners over a solid scrim. Below `sm` it becomes a full-width bottom sheet
  (rounded top, grab handle, safe-area padding). Compose:

    <Drawer open={open} onOpenChange={setOpen}>
      <DrawerContent size="md">
        <DrawerHeader>
          <DrawerTitle>User details</DrawerTitle>
          <DrawerDescription>Optional secondary line</DrawerDescription>
        </DrawerHeader>
        <DrawerBody>...</DrawerBody>
        <DrawerFooter>
          <Button>Save</Button>
          <DrawerClose asChild><Button variant="outline">Cancel</Button></DrawerClose>
        </DrawerFooter>
      </DrawerContent>
    </Drawer>
*/

const Drawer = DialogPrimitive.Root;
const DrawerTrigger = DialogPrimitive.Trigger;
const DrawerClose = DialogPrimitive.Close;
const DrawerPortal = DialogPrimitive.Portal;

const DrawerOverlay = React.forwardRef<
  React.ElementRef<typeof DialogPrimitive.Overlay>,
  React.ComponentPropsWithoutRef<typeof DialogPrimitive.Overlay>
>(({ className, ...props }, ref) => (
  <DialogPrimitive.Overlay
    ref={ref}
    className={cn(
      "fixed inset-0 z-50 bg-scrim duration-200 ease-jr data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=open]:animate-in data-[state=open]:fade-in-0",
      className,
    )}
    {...props}
  />
));
DrawerOverlay.displayName = "DrawerOverlay";

const drawerVariants = cva(
  [
    "fixed inset-y-0 z-50 flex h-full w-full flex-col border-border-strong bg-card text-card-foreground outline-none",
    // Below `sm`: bottom sheet. `max-sm:` keeps callers' own `max-md:` sheet
    // overrides in charge between `sm` and `md`.
    "max-sm:inset-x-0 max-sm:top-auto max-sm:bottom-0 max-sm:h-auto max-sm:max-h-[92dvh] max-sm:max-w-none max-sm:rounded-t-2xl max-sm:border-x-0 max-sm:border-t max-sm:pb-[env(safe-area-inset-bottom)] max-sm:duration-200 max-sm:ease-jr max-sm:data-[state=closed]:animate-out max-sm:data-[state=closed]:slide-out-to-bottom-full max-sm:data-[state=open]:animate-in max-sm:data-[state=open]:slide-in-from-bottom-full",
  ],
  {
    variants: {
      side: {
        right:
          "right-0 border-l data-[state=closed]:animate-drawer-out-right data-[state=open]:animate-drawer-in-right",
        left: "left-0 border-r duration-300 data-[state=closed]:animate-out data-[state=closed]:slide-out-to-left-full data-[state=closed]:ease-fluent-accelerate data-[state=open]:animate-in data-[state=open]:slide-in-from-left-full data-[state=open]:ease-jr",
      },
      size: {
        sm: "sm:max-w-[320px]",
        md: "sm:max-w-[480px]",
        lg: "sm:max-w-[640px]",
        full: "max-w-none",
      },
    },
    compoundVariants: [
      {
        side: "right",
        size: ["sm", "md", "lg"],
        className: "sm:rounded-l-2xl",
      },
      { side: "left", size: ["sm", "md", "lg"], className: "sm:rounded-r-2xl" },
    ],
    defaultVariants: { side: "right", size: "md" },
  },
);

export interface DrawerContentProps
  extends
    React.ComponentPropsWithoutRef<typeof DialogPrimitive.Content>,
    VariantProps<typeof drawerVariants> {
  /** Extra classes for the backdrop. */
  overlayClassName?: string;
}

const DrawerContent = React.forwardRef<
  React.ElementRef<typeof DialogPrimitive.Content>,
  DrawerContentProps
>(({ className, side, size, overlayClassName, children, ...props }, ref) => (
  <DrawerPortal>
    <DrawerOverlay className={overlayClassName} />
    <DialogPrimitive.Content
      ref={ref}
      className={cn(drawerVariants({ side, size }), className)}
      {...props}
    >
      <span
        aria-hidden
        data-slot="sheet-handle"
        className="mx-auto mt-2.5 h-1 w-9 shrink-0 rounded-full bg-neutral-bg6 sm:hidden"
      />
      {children}
    </DialogPrimitive.Content>
  </DrawerPortal>
));
DrawerContent.displayName = "DrawerContent";

export interface DrawerHeaderProps extends React.HTMLAttributes<HTMLDivElement> {
  /** Render the close (X) button. Defaults to true. */
  showClose?: boolean;
  closeLabel?: string;
  /** Extra header actions rendered before the close button. */
  actions?: React.ReactNode;
}

function DrawerHeader({
  className,
  children,
  showClose = true,
  closeLabel = "Close",
  actions,
  ...props
}: DrawerHeaderProps) {
  return (
    <div
      className={cn(
        "flex shrink-0 items-start gap-2 px-5 pt-4 pb-3 sm:px-6 sm:pt-6",
        className,
      )}
      {...props}
    >
      <div className="flex min-w-0 flex-1 flex-col gap-1">{children}</div>
      {actions ? (
        <div className="flex shrink-0 items-center gap-1">{actions}</div>
      ) : null}
      {showClose ? (
        <DialogPrimitive.Close
          aria-label={closeLabel}
          className="-mt-1.5 -mr-2 inline-flex size-10 shrink-0 items-center justify-center rounded-md text-neutral-fg2 focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover hover:text-neutral-fg1 active:bg-subtle-pressed sm:-mt-0.5 sm:size-8 sm:rounded-sm"
        >
          <X className="size-5" strokeWidth={ICON_STROKE} />
        </DialogPrimitive.Close>
      ) : null}
    </div>
  );
}
DrawerHeader.displayName = "DrawerHeader";

const DrawerTitle = React.forwardRef<
  React.ElementRef<typeof DialogPrimitive.Title>,
  React.ComponentPropsWithoutRef<typeof DialogPrimitive.Title>
>(({ className, ...props }, ref) => (
  <DialogPrimitive.Title
    ref={ref}
    className={cn("truncate text-title3 text-neutral-fg1", className)}
    {...props}
  />
));
DrawerTitle.displayName = "DrawerTitle";

const DrawerDescription = React.forwardRef<
  React.ElementRef<typeof DialogPrimitive.Description>,
  React.ComponentPropsWithoutRef<typeof DialogPrimitive.Description>
>(({ className, ...props }, ref) => (
  <DialogPrimitive.Description
    ref={ref}
    className={cn("text-body text-neutral-fg3", className)}
    {...props}
  />
));
DrawerDescription.displayName = "DrawerDescription";

function DrawerBody({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "min-h-0 flex-1 scrollbar-thin overflow-y-auto px-5 py-2 text-body sm:px-6",
        className,
      )}
      {...props}
    />
  );
}
DrawerBody.displayName = "DrawerBody";

function DrawerFooter({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "flex shrink-0 flex-wrap items-center gap-2 border-t border-neutral-stroke2 px-5 pt-4 pb-5 sm:px-6 sm:pb-6",
        className,
      )}
      {...props}
    />
  );
}
DrawerFooter.displayName = "DrawerFooter";

export {
  Drawer,
  Drawer as OverlayDrawer,
  DrawerTrigger,
  DrawerClose,
  DrawerPortal,
  DrawerOverlay,
  DrawerContent,
  DrawerHeader,
  DrawerTitle,
  DrawerDescription,
  DrawerBody,
  DrawerFooter,
  drawerVariants,
};
