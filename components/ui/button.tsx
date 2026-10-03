import * as React from "react";

import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

/*
  JagaRupa button (Terakota v2). Pure flat: fill changes only, no shadows.

  Variants and the legacy names that map onto them:
    primary      clay fill, white text          (aliases: default, gradient)
    outline      white surface + 1px line, espresso text (reads on canvas)
    secondary    sand fill, espresso text (inside white cards and sheets)
    dark         espresso fill (inverts in dark theme)
    subtle       transparent, sand fill on hover (alias: ghost)
    transparent  no fill, clay text on hover
    destructive  crimson fill
    link         inline clay text link
  `default` stays the clay-filled button because every existing call site
  without a `variant` is a primary action. Controls use the 12px radius and a
  44px default height (48px `lg`) so touch targets stay at 44px minimum.
*/

const disabledFill =
  "disabled:bg-neutral-bg3 disabled:text-neutral-fg3/70 aria-disabled:bg-neutral-bg3 aria-disabled:text-neutral-fg3/70";

const primary = `border-transparent bg-primary text-primary-foreground hover:bg-primary-hover active:bg-primary-pressed ${disabledFill}`;

const outlined = `border-border-strong bg-card text-neutral-fg1 hover:border-neutral-stroke1 hover:bg-subtle-hover active:bg-subtle-pressed ${disabledFill}`;

const neutral = `border-transparent bg-neutral-bg3 text-neutral-fg1 hover:bg-neutral-bg4 active:bg-neutral-bg5 ${disabledFill}`;

const subtle =
  "border-transparent bg-transparent text-neutral-fg2 hover:bg-subtle-hover hover:text-neutral-fg1 active:bg-subtle-pressed disabled:text-neutral-fg3/70 aria-disabled:text-neutral-fg3/70";

const buttonVariantsBase = cva(
  "inline-flex select-none items-center justify-center gap-2 whitespace-nowrap rounded-md border font-semibold transition-[color,background-color,border-color] duration-150 ease-jr focus-ring disabled:pointer-events-none aria-disabled:pointer-events-none [&_svg]:pointer-events-none [&_svg]:size-[18px] [&_svg]:shrink-0 [&_svg]:stroke-[1.75]",
  {
    variants: {
      variant: {
        default: primary,
        primary,
        gradient: primary,
        outline: outlined,
        secondary: neutral,
        dark: `border-transparent bg-foreground text-background hover:bg-foreground/90 active:bg-foreground/80 ${disabledFill}`,
        subtle,
        ghost: subtle,
        transparent:
          "border-transparent bg-transparent text-neutral-fg2 hover:text-brand-foreground active:text-brand-subtle-foreground disabled:text-neutral-fg3/70 aria-disabled:text-neutral-fg3/70",
        destructive: `border-transparent bg-destructive text-destructive-foreground hover:bg-destructive/90 active:bg-destructive/80 ${disabledFill}`,
        link: "border-transparent text-brand-foreground underline-offset-4 hover:text-primary-hover hover:underline disabled:text-neutral-fg3/70",
      },
      size: {
        default: "h-11 px-4 text-body",
        xs: "h-7 gap-1 px-2 text-caption [&_svg]:size-3.5",
        sm: "h-9 gap-1.5 px-3 text-caption [&_svg]:size-4",
        lg: "h-12 px-5 text-subtitle [&_svg]:size-5",
        icon: "size-11 px-0",
        "icon-sm": "size-9 px-0",
        "icon-lg": "size-12 px-0 [&_svg]:size-5",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  },
);

// Merged so size overrides (e.g. the svg size) win when used outside <Button>.
function buttonVariants(
  props?: Parameters<typeof buttonVariantsBase>[0],
): string {
  return cn(buttonVariantsBase(props));
}

export type ButtonVariant = NonNullable<
  VariantProps<typeof buttonVariantsBase>["variant"]
>;
export type ButtonSize = NonNullable<
  VariantProps<typeof buttonVariantsBase>["size"]
>;

export interface ButtonProps
  extends
    React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariantsBase> {
  asChild?: boolean;
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, ...props }, ref) => {
    const Comp = asChild ? Slot : "button";
    return (
      <Comp
        className={buttonVariants({ variant, size, className })}
        ref={ref}
        {...props}
      />
    );
  },
);
Button.displayName = "Button";

export { Button, buttonVariants };
