import * as React from "react";

import { cva, type VariantProps } from "class-variance-authority";
import { X } from "lucide-react";

import { cn } from "@/lib/utils";

/*
  Fluent 2 tag: 24px, 4px radius, tint surface. `default` / `brand` are the
  brand tint, `secondary` / `neutral` the neutral fill. `teal`, `purple` and
  `orange` are categorical tones (roles, sources, labels).
*/
const tagVariants = cva(
  "inline-flex h-6 max-w-full items-center gap-1 whitespace-nowrap rounded-sm border px-2 text-caption transition-colors duration-100 motion-reduce:transition-none [&_svg]:size-3.5 [&_svg]:shrink-0 [&_svg]:stroke-[1.5]",
  {
    variants: {
      variant: {
        default:
          "border-status-info-border bg-brand-subtle text-brand-subtle-foreground",
        brand:
          "border-status-info-border bg-brand-subtle text-brand-subtle-foreground",
        secondary: "border-neutral-stroke2 bg-neutral-bg4 text-neutral-fg1",
        neutral: "border-neutral-stroke2 bg-neutral-bg4 text-neutral-fg2",
        outline: "border-neutral-stroke1 bg-transparent text-neutral-fg1",
        success:
          "border-status-success-border bg-status-success-bg text-status-success-fg",
        warning:
          "border-status-warning-border bg-status-warning-bg text-status-warning-fg",
        destructive:
          "border-status-danger-border bg-status-danger-bg text-status-danger-fg",
        info: "border-status-info-border bg-status-info-bg text-status-info-fg",
        teal: "border-tone-teal-accent/40 bg-tone-teal-bg text-tone-teal-fg",
        purple:
          "border-tone-purple-accent/40 bg-tone-purple-bg text-tone-purple-fg",
        orange:
          "border-tone-orange-accent/40 bg-tone-orange-bg text-tone-orange-fg",
      },
    },
    defaultVariants: { variant: "default" },
  },
);

export interface TagProps
  extends
    React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof tagVariants> {
  onRemove?: () => void;
}

const Tag = React.forwardRef<HTMLSpanElement, TagProps>(
  ({ variant, onRemove, children, className, ...props }, ref) => (
    <span
      ref={ref}
      className={cn(tagVariants({ variant }), onRemove && "pr-1", className)}
      {...props}
    >
      {children}
      {onRemove ? (
        <button
          type="button"
          onClick={onRemove}
          className="ml-0.5 inline-flex size-4 items-center justify-center rounded-sm opacity-70 focus-ring transition-[opacity,background-color] duration-100 hover:bg-subtle-pressed hover:opacity-100"
          aria-label="Remove"
        >
          <X className="size-3" strokeWidth={1.5} />
        </button>
      ) : null}
    </span>
  ),
);
Tag.displayName = "Tag";

export { Tag, tagVariants };
