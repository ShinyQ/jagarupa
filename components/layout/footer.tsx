import type { ReactNode } from "react";

import { clsx } from "clsx";

import { APP_CONFIG } from "@/lib/config/constants";
import { formatAppVersion } from "@/lib/nav/shell-meta";

export type FooterProps = {
  children?: ReactNode;
  className?: string;
};

export function Footer({ children, className }: FooterProps) {
  return (
    <footer
      className={clsx(
        "px-4 py-4 text-caption text-muted-foreground hairline-t md:px-6",
        className,
      )}
    >
      {children ?? (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p>
            &copy; {new Date().getFullYear()} {APP_CONFIG.name}
          </p>
          <p className="metric">v{formatAppVersion()}</p>
        </div>
      )}
    </footer>
  );
}
