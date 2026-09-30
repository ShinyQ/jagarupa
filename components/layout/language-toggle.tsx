"use client";

import { useTransition } from "react";

import { useLocale, useTranslations } from "next-intl";
import { useRouter } from "next/navigation";

import { setLocaleAction } from "@/lib/actions/preferences/preferences.actions";
import { type AppLocale, LOCALES } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";

const SHORT_KEY = { id: "idShort", en: "enShort" } as const;

/**
 * Two-option language switch (FR-033). Persists `jr_locale` through a Server
 * Action, then refreshes so server components re-render in the new language.
 */
export function LanguageToggle({
  appearance = "subtle",
  className,
}: {
  appearance?: "appbar" | "subtle";
  className?: string;
}) {
  const t = useTranslations("common.language");
  const locale = useLocale();
  const router = useRouter();
  const [pending, startTransition] = useTransition();

  function choose(next: AppLocale) {
    if (next === locale || pending) return;
    startTransition(async () => {
      await setLocaleAction(next);
      router.refresh();
    });
  }

  return (
    <div
      role="group"
      aria-label={t("groupLabel")}
      aria-busy={pending || undefined}
      className={cn(
        "inline-flex shrink-0 items-center rounded-md border p-0.5",
        appearance === "appbar"
          ? "border-appbar-fg/40"
          : "border-neutral-stroke1 bg-card",
        className,
      )}
    >
      {LOCALES.map((option) => {
        const active = option === locale;
        return (
          <button
            key={option}
            type="button"
            lang={option}
            aria-pressed={active}
            // Name starts with the visible code (WCAG 2.5.3 label in name).
            aria-label={`${t(SHORT_KEY[option])} ${t(option)}`}
            title={t(option)}
            onClick={() => choose(option)}
            className={cn(
              "inline-flex h-10 min-w-11 items-center justify-center rounded-sm px-2 text-body font-semibold outline-hidden transition-colors duration-150 ease-fluent motion-reduce:transition-none",
              appearance === "appbar"
                ? cn(
                    "focus-ring-appbar",
                    active
                      ? "bg-appbar-fg text-appbar-bg"
                      : "text-appbar-fg hover:bg-appbar-hover",
                  )
                : cn(
                    "focus-ring",
                    active
                      ? "bg-primary text-primary-foreground"
                      : "text-neutral-fg2 hover:bg-subtle-hover hover:text-neutral-fg1",
                  ),
            )}
          >
            {t(SHORT_KEY[option])}
          </button>
        );
      })}
    </div>
  );
}
