"use client";

import { useCallback, useEffect, useState } from "react";

import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";

import { Search } from "lucide-react";

// Loaded on first open only, keeping Radix Dialog out of first-load JS (FR-032).
const CommandPalette = dynamic(() => import("./command-palette"), {
  ssr: false,
});

/**
 * Top-bar entry to the command palette (md and wider) plus the global
 * Ctrl/Cmd+K shortcut at every width.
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
        className="hidden h-11 shrink-0 items-center gap-2 rounded-md border border-appbar-fg/40 px-3 text-body text-appbar-fg outline-hidden focus-ring-appbar transition-colors duration-150 ease-fluent motion-reduce:transition-none hover:bg-appbar-hover active:bg-appbar-pressed md:inline-flex"
      >
        <Search aria-hidden strokeWidth={1.5} className="size-4" />
        <span>{t("trigger")}</span>
        <kbd className="rounded-sm border border-appbar-fg/40 px-1 font-sans text-caption">
          {shortcut}
        </kbd>
      </button>
      {loaded ? <CommandPalette open={open} onOpenChange={setOpen} /> : null}
    </>
  );
}
