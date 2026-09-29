import * as React from "react";

import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

/*
  Fluent 2 button.

  Fluent appearances and the legacy names that map onto them:
    primary      brand fill            (aliases: default, gradient)
    outline      Fluent "default":     neutral card fill + stroke1 (alias: secondary)
    subtle       transparent, hover bg (alias: ghost)
    transparent  no bg, brand text on hover
    destructive  danger fill
    link         inline brand text link
  `default` stays the brand-filled button because every existing call site
  without a `variant` is a primary action.
*/

const primary =
  "border-transparent bg-primary text-primary-foreground hover:bg-primary-hover active:bg-primary-pressed disabled:border-neutral-stroke2 disabled:bg-neutral-bg3 disabled:text-neutral-fg3/70 aria-disabled:border-neutral-stroke2 aria-disabled:bg-neutral-bg3 aria-disabled:text-neutral-fg3/70";

const neutral =
  "border-neutral-stroke1 bg-card text-neutral-fg1 hover:border-border-strong hover:bg-subtle-hover active:bg-subtle-pressed disabled:border-neutral-stroke2 disabled:bg-neutral-bg3 disabled:text-neutral-fg3/70 aria-disabled:border-neutral-stroke2 aria-disabled:bg-neutral-bg3 aria-disabled:text-neutral-fg3/70";

const subtle =
  "border-transparent bg-transparent text-neutral-fg2 hover:bg-subtle-hover hover:text-neutral-fg1 active:bg-subtle-pressed disabled:text-neutral-fg3/70 aria-disabled:text-neutral-fg3/70";

const buttonVariants = cva(
  "inline-flex select-none items-center justify-center gap-1.5 whitespace-nowrap rounded-sm border font-semibold transition-[color,background-color,border-color] duration-100 ease-fluent focus-ring disabled:pointer-events-none aria-disabled:pointer-events-none [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0 [&_svg]:stroke-[1.5]",
  {
    variants: {
      variant: {
        default: primary,
        primary,
        gradient: primary,
        outline: neutral,
        secondary: neutral,
        subtle,
        ghost: subtle,
        transparent:
          "border-transparent bg-transparent text-neutral-fg2 hover:text-brand-foreground active:text-brand-subtle-foreground disabled:text-neutral-fg3/70 aria-disabled:text-neutral-fg3/70",
        destructive:
          "border-transparent bg-destructive text-destructive-foreground hover:bg-destructive/90 active:bg-destructive/80 disabled:border-neutral-stroke2 disabled:bg-neutral-bg3 disabled:text-neutral-fg3/70",
        link: "border-transparent font-normal text-brand-foreground underline-offset-2 hover:text-primary-hover hover:underline disabled:text-neutral-fg3/70",
      },
      size: {
        default: "h-8 px-3 text-body",
        xs: "h-6 gap-1 px-1.5 text-caption [&_svg]:size-3.5",
        sm: "h-6 gap-1 px-2 text-caption",
        lg: "h-10 px-4 text-subtitle [&_svg]:size-5",
        icon: "size-8 px-0",
        "icon-sm": "size-6 px-0",
        "icon-lg": "size-10 px-0 [&_svg]:size-5",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  },
);

export type ButtonVariant = NonNullable<
  VariantProps<typeof buttonVariants>["variant"]
>;
export type ButtonSize = NonNullable<
  VariantProps<typeof buttonVariants>["size"]
>;

export interface ButtonProps
  extends
    React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, ...props }, ref) => {
    const Comp = asChild ? Slot : "button";
    return (
      <Comp
        className={cn(buttonVariants({ variant, size, className }))}
        ref={ref}
        {...props}
      />
    );
  },
);
Button.displayName = "Button";

export { Button, buttonVariants };
