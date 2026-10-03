import * as React from "react";

import { cva, type VariantProps } from "class-variance-authority";
import { X } from "lucide-react";

import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/*
  JagaRupa tag: 24px pill, caption semibold, flat tint fill with no border.
  `default` / `brand` are the clay tint, `secondary` / `neutral` the sand
  fill, `outline` a 1px line on transparent. Status intents use the status
  tints (success teal, warning amber, destructive crimson, info blue).
  `teal`, `purple` and `orange` are categorical tones (roles, sources, labels).
*/
const tagVariants = cva(
  "inline-flex h-6 max-w-full items-center gap-1 whitespace-nowrap rounded-full border border-transparent px-3 text-caption font-semibold transition-colors duration-150 ease-jr motion-reduce:transition-none [&_svg]:size-3.5 [&_svg]:shrink-0 [&_svg]:stroke-[1.75]",
  {
    variants: {
      variant: {
        default: "bg-brand-subtle text-brand-subtle-foreground",
        brand: "bg-brand-subtle text-brand-subtle-foreground",
        secondary: "bg-neutral-bg3 text-neutral-fg1",
        neutral: "bg-neutral-bg3 text-neutral-fg2",
        outline: "border-neutral-stroke1 bg-transparent text-neutral-fg1",
        success: "bg-status-success-bg text-status-success-fg",
        warning: "bg-status-warning-bg text-status-warning-fg",
        destructive: "bg-status-danger-bg text-status-danger-fg",
        info: "bg-status-info-bg text-status-info-fg",
        teal: "bg-tone-teal-bg text-tone-teal-fg",
        purple: "bg-tone-purple-bg text-tone-purple-fg",
        orange: "bg-tone-orange-bg text-tone-orange-fg",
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
          className="ml-0.5 inline-flex size-5 items-center justify-center rounded-full opacity-70 focus-ring transition-[opacity,background-color] duration-150 ease-jr hover:bg-neutral-fg1/10 hover:opacity-100"
          aria-label="Remove"
        >
          <X className="size-3.5" strokeWidth={ICON_STROKE} />
        </button>
      ) : null}
    </span>
  ),
);
Tag.displayName = "Tag";

export { Tag, tagVariants };
