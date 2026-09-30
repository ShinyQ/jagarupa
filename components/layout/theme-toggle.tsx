"use client";

import { useEffect, useState } from "react";

import { useTranslations } from "next-intl";

import { Moon, Sun } from "lucide-react";

import { AppBarButton } from "@/components/layout/app-bar-button";

/**
 * Persist the theme in a cookie so the server renders the correct `.dark`
 * class in the first HTML (no flash, no inline script).
 */
export function persistTheme(theme: "light" | "dark") {
  try {
    localStorage.setItem("theme", theme);
  } catch {
    /* storage unavailable (private mode) */
  }
  document.cookie = `theme=${theme}; path=/; max-age=31536000; samesite=lax`;
}

const THEME_EVENT = "jr-theme-change";

/** Apply and persist a theme, notifying every mounted toggle. */
export function applyTheme(theme: "light" | "dark") {
  document.documentElement.classList.toggle("dark", theme === "dark");
  persistTheme(theme);
  window.dispatchEvent(new Event(THEME_EVENT));
}

const subtleClass =
  "inline-flex size-11 shrink-0 items-center justify-center rounded-md text-neutral-fg2 outline-hidden focus-ring transition-colors duration-150 ease-fluent motion-reduce:transition-none hover:bg-subtle-hover hover:text-neutral-fg1 [&_svg]:size-5";

/** `appbar` (default) is white on brand for the header; `subtle` sits on neutral surfaces. */
export function ThemeToggle({
  appearance = "appbar",
}: { appearance?: "appbar" | "subtle" } = {}) {
  const t = useTranslations("common.theme");
  const [isDark, setIsDark] = useState(false);
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
    const sync = () =>
      setIsDark(document.documentElement.classList.contains("dark"));
    sync();
    window.addEventListener(THEME_EVENT, sync);
    return () => window.removeEventListener(THEME_EVENT, sync);
  }, []);

  function toggle() {
    applyTheme(isDark ? "light" : "dark");
  }

  const label = isDark ? t("toLight") : t("toDark");
  const icon =
    mounted && isDark ? <Sun strokeWidth={1.5} /> : <Moon strokeWidth={1.5} />;

  if (appearance === "subtle") {
    return (
      <button
        type="button"
        onClick={toggle}
        aria-label={label}
        title={label}
        className={subtleClass}
      >
        {icon}
      </button>
    );
  }

  return (
    <AppBarButton
      onClick={toggle}
      aria-label={label}
      title={label}
      className="size-11"
    >
      {icon}
    </AppBarButton>
  );
}
