"use client";

import * as React from "react";

import { ArrowUp } from "lucide-react";

import { cn } from "@/lib/utils";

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
        "fixed right-6 bottom-6 z-40 flex size-10 items-center justify-center rounded-full border border-border-strong bg-card text-neutral-fg1 focus-ring transition-colors duration-100 ease-fluent hover:bg-subtle-hover active:bg-subtle-pressed",
        className,
      )}
      aria-label="Back to top"
    >
      <ArrowUp className="size-5" strokeWidth={1.5} />
    </button>
  );
}
