import * as React from "react";

import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

/*
  JagaRupa avatar: circular (or 12px square), initials fallback in semibold.
  color: brand (default, clay-100 fill with clay-800 initials) | neutral |
  colorful (stable tint derived from the name).
*/
const avatarVariants = cva(
  "relative inline-flex shrink-0 select-none items-center justify-center overflow-hidden font-semibold",
  {
    variants: {
      size: {
        xs: "size-6 text-2xs",
        sm: "size-8 text-caption",
        md: "size-10 text-body",
        lg: "size-12 text-subtitle",
        xl: "size-16 text-title3",
      },
      shape: {
        circular: "rounded-full",
        square: "rounded-md",
      },
      color: {
        neutral: "bg-neutral-bg6 text-neutral-fg2",
        brand:
          "bg-clay-100 text-clay-800 dark:bg-brand-subtle dark:text-brand-subtle-foreground",
        colorful: "",
      },
    },
    defaultVariants: { size: "md", shape: "circular", color: "brand" },
  },
);

const colorfulPalette = [
  "bg-clay-100 text-clay-800 dark:bg-brand-subtle dark:text-brand-subtle-foreground",
  "bg-status-success-bg text-status-success-fg",
  "bg-status-warning-bg text-status-warning-fg",
  "bg-status-danger-bg text-status-danger-fg",
  "bg-[hsl(var(--chart-2)/0.16)] text-[hsl(var(--chart-2))]",
  "bg-[hsl(var(--chart-3)/0.14)] text-[hsl(var(--chart-3))]",
  "bg-[hsl(var(--chart-4)/0.16)] text-[hsl(var(--chart-4))]",
  "bg-[hsl(var(--chart-5)/0.18)] text-[hsl(var(--chart-5))]",
];

function hashName(name: string) {
  let h = 0;
  for (let i = 0; i < name.length; i++) h = (h * 31 + name.charCodeAt(i)) | 0;
  return Math.abs(h);
}

export interface AvatarProps
  extends
    Omit<React.HTMLAttributes<HTMLDivElement>, "color">,
    VariantProps<typeof avatarVariants> {
  src?: string | null;
  alt?: string;
  fallback?: string;
}

const Avatar = React.forwardRef<HTMLDivElement, AvatarProps>(
  ({ src, alt, fallback, size, shape, color, className, ...props }, ref) => {
    const source = fallback ?? alt ?? "?";
    const initials = source
      .split(" ")
      .filter(Boolean)
      .map((w) => w[0])
      .join("")
      .slice(0, 2)
      .toUpperCase();

    return (
      <div
        ref={ref}
        className={cn(
          avatarVariants({ size, shape, color }),
          color === "colorful" &&
            colorfulPalette[hashName(source) % colorfulPalette.length],
          className,
        )}
        {...props}
      >
        {src ? (
          <img src={src} alt={alt ?? ""} className="size-full object-cover" />
        ) : (
          <span>{initials || "?"}</span>
        )}
      </div>
    );
  },
);
Avatar.displayName = "Avatar";

export { Avatar, avatarVariants };
