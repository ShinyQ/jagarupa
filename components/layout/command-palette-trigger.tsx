"use client";

import { useCallback, useEffect, useState } from "react";

import dynamic from "next/dynamic";

import { Search } from "lucide-react";
import { useTranslations } from "next-intl";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

// Loaded on first open only, keeping Radix Dialog out of first-load JS (FR-032).
const CommandPalette = dynamic(() => import("./command-palette"), {
  ssr: false,
});

/**
 * Rail entry to the command palette (md and wider) plus the global Ctrl/Cmd+K
 * shortcut at every width (the rail stays mounted below md, only hidden).
 */
export function CommandPaletteTrigger() {
  const t = useTranslations("common.palette");
  const [open, setOpen] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const [mac, setMac] = useState(false);

  const show = useCallback(() => {
    setLoaded(true);
    setOpen(true);
  }, []);

  useEffect(() => {
    setMac(/Mac|iPhone|iPad/.test(navigator.platform));
    const onKey = (e: KeyboardEvent) => {
      if (!(e.metaKey || e.ctrlKey) || e.altKey || e.shiftKey) return;
      if (e.key.toLowerCase() !== "k") return;
      e.preventDefault();
      setLoaded(true);
      setOpen((o) => !o);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const shortcut = mac ? "\u2318K" : "Ctrl+K";

  return (
    <>
      <button
        type="button"
        onClick={show}
        aria-label={t("open")}
        aria-haspopup="dialog"
        aria-keyshortcuts="Meta+K Control+K"
        className="flex h-11 w-full shrink-0 items-center gap-3 rounded-md border border-nav-border px-3 text-body text-nav-fg outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-nav-hover-bg hover:text-nav-active-fg active:bg-nav-pressed-bg motion-reduce:transition-none"
      >
        <Search
          aria-hidden
          strokeWidth={ICON_STROKE}
          className="size-5 text-nav-icon"
        />
        <span className="min-w-0 flex-1 truncate text-left">
          {t("trigger")}
        </span>
        <kbd className="rounded-sm border border-nav-border px-1.5 font-sans text-caption text-nav-section-fg">
          {shortcut}
        </kbd>
      </button>
      {loaded ? <CommandPalette open={open} onOpenChange={setOpen} /> : null}
    </>
  );
}
