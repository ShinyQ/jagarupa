"use client";

import * as React from "react";

import { ArrowUp } from "lucide-react";

import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export type BackToTopProps = {
  threshold?: number;
  className?: string;
};

export function BackToTop({ threshold = 400, className }: BackToTopProps) {
  const [visible, setVisible] = React.useState(false);

  React.useEffect(() => {
    function onScroll() {
      setVisible(window.scrollY > threshold);
    }
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, [threshold]);

  if (!visible) return null;

  return (
    <button
      type="button"
      onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
      className={cn(
        "fixed right-4 bottom-[calc(5.5rem+env(safe-area-inset-bottom))] z-40 flex size-11 items-center justify-center rounded-full border border-border-strong bg-card text-neutral-fg1 focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed md:right-6 md:bottom-6",
        className,
      )}
      aria-label="Back to top"
    >
      <ArrowUp className="size-5" strokeWidth={ICON_STROKE} />
    </button>
  );
}
