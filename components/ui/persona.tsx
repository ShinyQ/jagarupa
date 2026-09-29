import * as React from "react";

import { Avatar, type AvatarProps } from "@/components/ui/avatar";
import { cn } from "@/lib/utils";

/*
  Fluent 2 persona: avatar + primary name + secondary / tertiary lines.
*/

export type PersonaSize = "sm" | "md" | "lg";

export interface PersonaProps extends Omit<
  React.HTMLAttributes<HTMLDivElement>,
  "color"
> {
  name: React.ReactNode;
  secondaryText?: React.ReactNode;
  tertiaryText?: React.ReactNode;
  /** Image URL for the avatar. */
  src?: string | null;
  /** Initials source when `name` is not a plain string. */
  fallback?: string;
  avatarColor?: AvatarProps["color"];
  size?: PersonaSize;
}

const avatarSize: Record<PersonaSize, AvatarProps["size"]> = {
  sm: "xs",
  md: "sm",
  lg: "md",
};

const Persona = React.forwardRef<HTMLDivElement, PersonaProps>(
  (
    {
      name,
      secondaryText,
      tertiaryText,
      src,
      fallback,
      avatarColor = "colorful",
      size = "md",
      className,
      ...props
    },
    ref,
  ) => (
    <div
      ref={ref}
      className={cn("flex min-w-0 items-center gap-2", className)}
      {...props}
    >
      <Avatar
        src={src}
        size={avatarSize[size]}
        color={avatarColor}
        fallback={fallback ?? (typeof name === "string" ? name : undefined)}
        alt={typeof name === "string" ? name : undefined}
      />
      <div className="flex min-w-0 flex-col">
        <span
          className={cn(
            "truncate text-neutral-fg1",
            size === "lg" ? "text-subtitle" : "text-body",
          )}
        >
          {name}
        </span>
        {secondaryText ? (
          <span className="truncate text-caption text-neutral-fg3">
            {secondaryText}
          </span>
        ) : null}
        {tertiaryText && size !== "sm" ? (
          <span className="truncate text-caption text-neutral-fg3">
            {tertiaryText}
          </span>
        ) : null}
      </div>
    </div>
  ),
);
Persona.displayName = "Persona";

export { Persona };
