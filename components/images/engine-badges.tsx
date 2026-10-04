"use client";

import { badgeVariants } from "@/components/ui/badge";
import type { EngineCapabilityBadge, EngineSpeed } from "@/lib/types/images";
import { cn } from "@/lib/utils";

import { useEngineText } from "./use-engine-text";

/** Speed and capability badges as text chips (never color alone, FR-015). */
export function EngineBadges({
  speed,
  badges,
  id,
  className,
}: {
  speed: EngineSpeed;
  badges: readonly EngineCapabilityBadge[];
  /** Lets an option point `aria-describedby` at the badge list. */
  id?: string;
  className?: string;
}) {
  const { t, badgeLabel } = useEngineText();
  const speedText = t("images.speedLabel", {
    speed: t(`images.speed.${speed}`),
  });
  return (
    <span
      id={id}
      role="list"
      className={cn("flex flex-wrap gap-1.5", className)}
    >
      <span
        role="listitem"
        className={badgeVariants({
          appearance: "tint",
          color: "brand",
          size: "lg",
        })}
      >
        {speedText}
      </span>
      {badges.map((badge) => (
        <span
          key={badge}
          role="listitem"
          className={badgeVariants({
            appearance: "outline",
            color:
              badge === "preview" || badge === "experimental"
                ? "warning"
                : "neutral",
            size: "lg",
          })}
        >
          {badgeLabel(badge)}
        </span>
      ))}
    </span>
  );
}
