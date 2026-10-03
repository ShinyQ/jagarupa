import * as React from "react";

import { cn } from "@/lib/utils";

export interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  /** Clickable card: hover strengthens the border, press tints the fill. */
  interactive?: boolean;
}

/*
  JagaRupa card: white work surface (warm dark surface in dark mode) on the
  canvas, 16px radius, 1px warm line, pure flat. Sections pad 16px on mobile
  and 20px from md up via the `--card-p` custom property, so a caller's
  `p-*` override on a section still wins cleanly.
*/
const Card = React.forwardRef<HTMLDivElement, CardProps>(
  ({ className, interactive = false, ...props }, ref) => (
    <div
      ref={ref}
      data-interactive={interactive || undefined}
      className={cn(
        "relative rounded-lg border border-neutral-stroke2 bg-card text-card-foreground transition-[border-color,background-color] duration-150 ease-jr [--card-p:1rem] motion-reduce:transition-none md:[--card-p:1.25rem]",
        interactive &&
          "cursor-pointer focus-ring hover:border-border-strong active:bg-neutral-bg2",
        className,
      )}
      {...props}
    />
  ),
);
Card.displayName = "Card";

export interface CardHeaderProps extends React.HTMLAttributes<HTMLDivElement> {
  /**
   * Right-aligned header action (e.g. a "View all" `Link` or a subtle
   * button). Children stack on the left.
   */
  action?: React.ReactNode;
}

const CardHeader = React.forwardRef<HTMLDivElement, CardHeaderProps>(
  ({ className, action, children, ...props }, ref) => {
    if (action !== undefined && action !== null) {
      return (
        <div
          ref={ref}
          className={cn(
            "flex items-start justify-between gap-3 p-[var(--card-p,1.25rem)]",
            className,
          )}
          {...props}
        >
          <div className="flex min-w-0 flex-1 flex-col gap-1">{children}</div>
          <CardAction>{action}</CardAction>
        </div>
      );
    }
    return (
      <div
        ref={ref}
        className={cn(
          "flex flex-col gap-1 p-[var(--card-p,1.25rem)]",
          className,
        )}
        {...props}
      >
        {children}
      </div>
    );
  },
);
CardHeader.displayName = "CardHeader";

/** Right-aligned action slot for a card header ("View all", menu button). */
const CardAction = React.forwardRef<
  HTMLDivElement,
  React.HTMLAttributes<HTMLDivElement>
>(({ className, ...props }, ref) => (
  <div
    ref={ref}
    data-slot="card-action"
    className={cn(
      "ml-auto flex shrink-0 items-center gap-1 self-start text-body",
      className,
    )}
    {...props}
  />
));
CardAction.displayName = "CardAction";

const CardTitle = React.forwardRef<
  HTMLParagraphElement,
  React.HTMLAttributes<HTMLHeadingElement>
>(({ className, ...props }, ref) => (
  <h3
    ref={ref}
    className={cn("text-subtitle text-neutral-fg1", className)}
    {...props}
  />
));
CardTitle.displayName = "CardTitle";

const CardDescription = React.forwardRef<
  HTMLParagraphElement,
  React.HTMLAttributes<HTMLParagraphElement>
>(({ className, ...props }, ref) => (
  <p
    ref={ref}
    className={cn("text-body text-neutral-fg3", className)}
    {...props}
  />
));
CardDescription.displayName = "CardDescription";

const CardContent = React.forwardRef<
  HTMLDivElement,
  React.HTMLAttributes<HTMLDivElement>
>(({ className, ...props }, ref) => (
  <div
    ref={ref}
    className={cn("p-[var(--card-p,1.25rem)] pt-0", className)}
    {...props}
  />
));
CardContent.displayName = "CardContent";

const CardFooter = React.forwardRef<
  HTMLDivElement,
  React.HTMLAttributes<HTMLDivElement>
>(({ className, ...props }, ref) => (
  <div
    ref={ref}
    className={cn(
      "flex items-center gap-2 p-[var(--card-p,1.25rem)] pt-0",
      className,
    )}
    {...props}
  />
));
CardFooter.displayName = "CardFooter";

export {
  Card,
  CardHeader,
  CardAction,
  CardFooter,
  CardTitle,
  CardDescription,
  CardContent,
};
