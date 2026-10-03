import * as React from "react";

import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

/*
  JagaRupa link. Clay text with a 4px underline offset, underlined on hover
  (always underlined when `inline`). Use `asChild` to style a
  framework link, e.g. <Link asChild><NextLink href="/x">View all</NextLink></Link>.
*/
const linkVariants = cva(
  "inline-flex items-center gap-1 rounded-xs font-medium underline-offset-4 transition-colors duration-150 ease-jr focus-ring hover:underline aria-disabled:pointer-events-none aria-disabled:text-neutral-fg3/70 aria-disabled:no-underline [&_svg]:size-4 [&_svg]:shrink-0 [&_svg]:stroke-[1.75]",
  {
    variants: {
      appearance: {
        default:
          "text-brand-foreground hover:text-primary-hover active:text-primary-pressed",
        subtle:
          "text-neutral-fg2 hover:text-neutral-fg1 active:text-neutral-fg2",
      },
      inline: {
        true: "inline underline",
        false: "",
      },
    },
    defaultVariants: { appearance: "default", inline: false },
  },
);

export interface LinkProps
  extends
    React.AnchorHTMLAttributes<HTMLAnchorElement>,
    VariantProps<typeof linkVariants> {
  asChild?: boolean;
  disabled?: boolean;
}

const Link = React.forwardRef<HTMLAnchorElement, LinkProps>(
  (
    { className, appearance, inline, asChild = false, disabled, ...props },
    ref,
  ) => {
    const Comp = asChild ? Slot : "a";
    return (
      <Comp
        ref={ref}
        aria-disabled={disabled || undefined}
        className={cn(linkVariants({ appearance, inline }), className)}
        {...props}
      />
    );
  },
);
Link.displayName = "Link";

export { Link, Link as TextLink, linkVariants };
