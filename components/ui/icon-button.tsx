import * as React from "react";

import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

/*
  Fluent icon-only button. `ghost` (default) and `subtle` are the Fluent
  subtle appearance; `outline` is Fluent default; `default` / `primary` are
  the brand fill.
*/
const iconButtonVariants = cva(
  "inline-flex shrink-0 items-center justify-center rounded-sm border transition-[color,background-color,border-color] duration-100 ease-fluent focus-ring disabled:pointer-events-none disabled:text-neutral-fg3/60 [&_svg]:shrink-0 [&_svg]:stroke-[1.5]",
  {
    variants: {
      variant: {
        default:
          "border-transparent bg-primary text-primary-foreground hover:bg-primary-hover active:bg-primary-pressed disabled:bg-neutral-bg3",
        primary:
          "border-transparent bg-primary text-primary-foreground hover:bg-primary-hover active:bg-primary-pressed disabled:bg-neutral-bg3",
        outline:
          "border-neutral-stroke1 bg-card text-neutral-fg1 hover:bg-subtle-hover active:bg-subtle-pressed",
        ghost:
          "border-transparent bg-transparent text-neutral-fg2 hover:bg-subtle-hover hover:text-neutral-fg1 active:bg-subtle-pressed",
        subtle:
          "border-transparent bg-transparent text-neutral-fg2 hover:bg-subtle-hover hover:text-neutral-fg1 active:bg-subtle-pressed",
        transparent:
          "border-transparent bg-transparent text-neutral-fg2 hover:text-brand-foreground",
        destructive:
          "border-transparent bg-destructive text-destructive-foreground hover:bg-destructive/90 disabled:bg-neutral-bg3",
      },
      size: {
        sm: "size-6 [&_svg]:size-4",
        md: "size-8 [&_svg]:size-4",
        lg: "size-10 [&_svg]:size-5",
      },
    },
    defaultVariants: { variant: "ghost", size: "md" },
  },
);

export interface IconButtonProps
  extends
    React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof iconButtonVariants> {
  "aria-label": string;
}

const IconButton = React.forwardRef<HTMLButtonElement, IconButtonProps>(
  ({ variant, size, className, type = "button", ...props }, ref) => (
    <button
      ref={ref}
      type={type}
      className={cn(iconButtonVariants({ variant, size }), className)}
      {...props}
    />
  ),
);
IconButton.displayName = "IconButton";

export { IconButton, iconButtonVariants };
