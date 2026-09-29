import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

export type NavbarProps = {
  title?: string;
  actions?: ReactNode;
  className?: string;
};

export function Navbar({ title, actions, className }: NavbarProps) {
  return (
    <header
      className={cn(
        "flex h-12 items-center justify-between bg-appbar-bg px-4 text-appbar-fg md:px-6",
        className,
      )}
    >
      {title ? (
        <h2 className="text-subtitle text-appbar-fg">{title}</h2>
      ) : (
        <div />
      )}
      {actions ? (
        <div className="flex items-center gap-2">{actions}</div>
      ) : null}
    </header>
  );
}
