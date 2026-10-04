import type { ReactNode } from "react";

import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";

/** One brand board tile: Bricolage heading row with markers and actions, then the body. */
export function SectionShell({
  id,
  title,
  markers,
  actions,
  children,
  className,
}: {
  id: string;
  title: string;
  markers?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <Card
      className={cn("min-w-0 p-4 md:p-5", className)}
      aria-labelledby={`kit-${id}`}
      role="region"
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex min-w-0 flex-wrap items-center gap-2">
          <h2 id={`kit-${id}`} className="text-title3 text-neutral-fg1">
            {title}
          </h2>
          {markers}
        </div>
        {actions ? <div className="flex flex-wrap gap-2">{actions}</div> : null}
      </div>
      <div className="mt-4">{children}</div>
    </Card>
  );
}
