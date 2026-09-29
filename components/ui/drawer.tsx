"use client";

import * as React from "react";

import * as DialogPrimitive from "@radix-ui/react-dialog";
import { cva, type VariantProps } from "class-variance-authority";
import { X } from "lucide-react";

import { cn } from "@/lib/utils";

/*
  Fluent 2 OverlayDrawer (Radix Dialog). Slides in from the right (default)
  or left over a dimmed backdrop. Compose:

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
      "fixed inset-0 z-50 bg-scrim duration-200 ease-fluent data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=open]:animate-in data-[state=open]:fade-in-0",
      className,
    )}
    {...props}
  />
));
DrawerOverlay.displayName = "DrawerOverlay";

const drawerVariants = cva(
  "fixed inset-y-0 z-50 flex h-full w-full flex-col border-border-strong bg-card text-card-foreground outline-none",
  {
    variants: {
      side: {
        right:
          "right-0 border-l data-[state=closed]:animate-drawer-out-right data-[state=open]:animate-drawer-in-right",
        left: "left-0 border-r duration-300 data-[state=closed]:animate-out data-[state=closed]:slide-out-to-left-full data-[state=closed]:ease-fluent-accelerate data-[state=open]:animate-in data-[state=open]:slide-in-from-left-full data-[state=open]:ease-fluent-decelerate",
      },
      size: {
        sm: "sm:max-w-[320px]",
        md: "sm:max-w-[480px]",
        lg: "sm:max-w-[640px]",
        full: "max-w-none",
      },
    },
    compoundVariants: [
      { side: "right", size: ["sm", "md", "lg"], className: "sm:rounded-l-lg" },
      { side: "left", size: ["sm", "md", "lg"], className: "sm:rounded-r-lg" },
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
        "flex shrink-0 items-start gap-2 px-6 pt-6 pb-3",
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
          className="-mt-0.5 -mr-2 inline-flex size-8 shrink-0 items-center justify-center rounded-sm text-neutral-fg2 focus-ring transition-colors duration-100 hover:bg-subtle-hover hover:text-neutral-fg1 active:bg-subtle-pressed"
        >
          <X className="size-5" strokeWidth={1.5} />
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
        "min-h-0 flex-1 scrollbar-thin overflow-y-auto px-6 py-2 text-body",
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
        "flex shrink-0 flex-wrap items-center gap-2 px-6 pt-4 pb-6",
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
