import * as React from "react";

import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

/*
  Alert uses the Fluent MessageBar look (status tint, 4px radius). Prefer
  `MessageBar` for new code; Alert keeps the shadcn composition API.
*/
const alertVariants = cva(
  "relative w-full rounded-sm border px-3 py-2.5 text-body text-neutral-fg1 [&>svg]:absolute [&>svg]:top-3 [&>svg]:left-3 [&>svg]:size-4 [&>svg]:stroke-[1.5] [&>svg~*]:pl-6",
  {
    variants: {
      variant: {
        default:
          "border-neutral-stroke2 bg-neutral-bg3 [&>svg]:text-neutral-fg3",
        destructive:
          "border-status-danger-border bg-status-danger-bg [&>svg]:text-status-danger-fg",
        success:
          "border-status-success-border bg-status-success-bg [&>svg]:text-status-success-fg",
        warning:
          "border-status-warning-border bg-status-warning-bg [&>svg]:text-status-warning-fg",
        info: "border-status-info-border bg-status-info-bg [&>svg]:text-brand-foreground",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
);

const Alert = React.forwardRef<
  HTMLDivElement,
  React.HTMLAttributes<HTMLDivElement> & VariantProps<typeof alertVariants>
>(({ className, variant, ...props }, ref) => (
  <div
    ref={ref}
    role="alert"
    className={cn(alertVariants({ variant }), className)}
    {...props}
  />
));
Alert.displayName = "Alert";

const AlertTitle = React.forwardRef<
  HTMLParagraphElement,
  React.HTMLAttributes<HTMLHeadingElement>
>(({ className, ...props }, ref) => (
  <h5
    ref={ref}
    className={cn("mb-0.5 text-body font-semibold", className)}
    {...props}
  />
));
AlertTitle.displayName = "AlertTitle";

const AlertDescription = React.forwardRef<
  HTMLParagraphElement,
  React.HTMLAttributes<HTMLParagraphElement>
>(({ className, ...props }, ref) => (
  <div
    ref={ref}
    className={cn("text-body text-neutral-fg1 [&_p]:leading-5", className)}
    {...props}
  />
));
AlertDescription.displayName = "AlertDescription";

export { Alert, AlertTitle, AlertDescription, alertVariants };
