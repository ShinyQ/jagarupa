import * as React from "react";

import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

/*
  JagaRupa icon-only button. `ghost` (default) and `subtle` are transparent
  with a sand fill on hover; `outline` is the sand fill; `dark` is espresso;
  `default` / `primary` are the clay fill. 12px radius, 44px default target,
  18px lucide icons at 1.75 stroke. Pure flat, no shadows.
*/
const disabledFill = "disabled:bg-neutral-bg3 disabled:text-neutral-fg3/70";

const iconButtonVariants = cva(
  "inline-flex shrink-0 items-center justify-center rounded-md border transition-[color,background-color,border-color] duration-150 ease-jr focus-ring disabled:pointer-events-none disabled:text-neutral-fg3/60 [&_svg]:shrink-0 [&_svg]:stroke-[1.75]",
  {
    variants: {
      variant: {
        default: `border-transparent bg-primary text-primary-foreground hover:bg-primary-hover active:bg-primary-pressed ${disabledFill}`,
        primary: `border-transparent bg-primary text-primary-foreground hover:bg-primary-hover active:bg-primary-pressed ${disabledFill}`,
        outline: `border-transparent bg-neutral-bg3 text-neutral-fg1 hover:bg-neutral-bg4 active:bg-neutral-bg5 ${disabledFill}`,
        dark: `border-transparent bg-foreground text-background hover:bg-foreground/90 active:bg-foreground/80 ${disabledFill}`,
        ghost:
          "border-transparent bg-transparent text-neutral-fg2 hover:bg-subtle-hover hover:text-neutral-fg1 active:bg-subtle-pressed",
        subtle:
          "border-transparent bg-transparent text-neutral-fg2 hover:bg-subtle-hover hover:text-neutral-fg1 active:bg-subtle-pressed",
        transparent:
          "border-transparent bg-transparent text-neutral-fg2 hover:text-brand-foreground",
        destructive: `border-transparent bg-destructive text-destructive-foreground hover:bg-destructive/90 active:bg-destructive/80 ${disabledFill}`,
      },
      size: {
        sm: "size-9 [&_svg]:size-4",
        md: "size-11 [&_svg]:size-[18px]",
        lg: "size-12 [&_svg]:size-5",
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
