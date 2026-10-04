import * as React from "react";

import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

/*
  Alert uses the JagaRupa MessageBar look (status tint fill, status line,
  12px radius, a leading svg drawn as a 28px tinted circle). Prefer
  `MessageBar` for new code; Alert keeps the shadcn composition API.
*/
const alertVariants = cva(
  "relative w-full rounded-md border px-3 py-3 text-body text-neutral-fg1 [&>svg]:absolute [&>svg]:top-2.5 [&>svg]:left-3 [&>svg]:size-7 [&>svg]:rounded-full [&>svg]:bg-current/15 [&>svg]:p-1.5 [&>svg]:stroke-[1.75] [&>svg~*]:pl-10",
  {
    variants: {
      variant: {
        default:
          "border-neutral-stroke2 bg-neutral-bg3 [&>svg]:text-neutral-fg2",
        destructive:
          "border-status-danger-border bg-status-danger-bg [&>svg]:text-status-danger-fg [&_h5]:text-status-danger-fg",
        success:
          "border-status-success-border bg-status-success-bg [&>svg]:text-status-success-fg [&_h5]:text-status-success-fg",
        warning:
          "border-status-warning-border bg-status-warning-bg [&>svg]:text-status-warning-fg [&_h5]:text-status-warning-fg",
        info: "border-status-info-border bg-status-info-bg [&>svg]:text-status-info-fg [&_h5]:text-status-info-fg",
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
