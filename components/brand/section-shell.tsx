import type { ReactNode } from "react";

import { Card } from "@/components/ui/card";

/** One kit card section: heading row with markers and actions, then the body. */
export function SectionShell({
  id,
  title,
  markers,
  actions,
  children,
}: {
  id: string;
  title: string;
  markers?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
}) {
  return (
    <Card className="p-4" aria-labelledby={`kit-${id}`} role="region">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h2 id={`kit-${id}`} className="text-subtitle font-semibold text-neutral-fg1">
            {title}
          </h2>
          {markers}
        </div>
        {actions ? <div className="flex flex-wrap gap-2">{actions}</div> : null}
      </div>
      <div className="mt-3">{children}</div>
    </Card>
  );
}
