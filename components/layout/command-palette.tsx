"use client";

import {
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  useTransition,
} from "react";

import { useRouter } from "next/navigation";

import * as DialogPrimitive from "@radix-ui/react-dialog";
import {
  CornerDownLeft,
  GalleryVerticalEnd,
  History,
  ImageIcon,
  Languages,
  type LucideIcon,
  Moon,
  Scale,
  Search,
  Settings,
  Sun,
  UserRound,
  X,
} from "lucide-react";
import { useLocale, useTranslations } from "next-intl";

import { applyTheme } from "@/components/layout/theme-toggle";
import {
  Dialog,
  DialogDescription,
  DialogOverlay,
  DialogPortal,
  DialogTitle,
} from "@/components/ui/dialog";
import { setLocaleAction } from "@/lib/actions/preferences/preferences.actions";
import { isLocale } from "@/lib/i18n/locale";
import {
  ACCOUNT_HREF,
  AUDIT_HREF,
  CAMPAIGNS_HREF,
  ENGINE_SETTINGS_HREF,
  RULES_HREF,
  SELLER_MENU,
  SHOP_SETTINGS_HREF,
} from "@/lib/nav/seller-menu";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

type Entry = {
  id: string;
  group: "pages" | "actions";
  label: string;
  icon: LucideIcon;
  run: () => void;
};

/**
 * Seller command palette (FR-002, T099). Loaded on first open by
 * `CommandPaletteTrigger`, so it never counts toward first-load JS.
 */
export default function CommandPalette({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const t = useTranslations("common.palette");
  const tNav = useTranslations("common.nav");
  const tAudit = useTranslations("audit");
  const tAccount = useTranslations("seller.account");
  const tTheme = useTranslations("common.theme");
  const tLang = useTranslations("common.language");
  const rawLocale = useLocale();
  const router = useRouter();
  const [, startTransition] = useTransition();
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const [isDark, setIsDark] = useState(false);
  const listRef = useRef<HTMLUListElement>(null);
  const ids = useId();

  useEffect(() => {
    if (!open) return;
    setQuery("");
    setActive(0);
    setIsDark(document.documentElement.classList.contains("dark"));
  }, [open]);

  const entries = useMemo<Entry[]>(() => {
    const close = () => onOpenChange(false);
    const go = (href: string) => () => {
      close();
      router.push(href);
    };
    const otherLocale = isLocale(rawLocale) && rawLocale === "en" ? "id" : "en";
    return [
      ...SELLER_MENU.map((item) => ({
        id: `nav-${item.id}`,
        group: "pages" as const,
        label: tNav(item.labelKey),
        icon: item.icon,
        run: go(item.href),
      })),
      {
        id: "nav-campaigns",
        group: "pages",
        label: tNav("campaigns"),
        icon: GalleryVerticalEnd,
        run: go(CAMPAIGNS_HREF),
      },
      {
        id: "nav-account",
        group: "pages",
        label: tNav("account"),
        icon: UserRound,
        run: go(ACCOUNT_HREF),
      },
      {
        id: "nav-settings",
        group: "pages",
        label: t("settings"),
        icon: Settings,
        run: go(SHOP_SETTINGS_HREF),
      },
      {
        id: "nav-engines",
        group: "pages",
        label: t("engines"),
        icon: ImageIcon,
        run: go(ENGINE_SETTINGS_HREF),
      },
      {
        id: "nav-audit",
        group: "pages",
        label: tAudit("nav"),
        icon: History,
        run: go(AUDIT_HREF),
      },
      {
        id: "nav-rules",
        group: "pages",
        label: tAccount("rulesLink"),
        icon: Scale,
        run: go(RULES_HREF),
      },
      {
        id: "action-language",
        group: "actions",
        label: t("switchLanguage", { language: tLang(otherLocale) }),
        icon: Languages,
        run: () => {
          close();
          startTransition(async () => {
            await setLocaleAction(otherLocale);
            router.refresh();
          });
        },
      },
      {
        id: "action-theme",
        group: "actions",
        label: isDark ? tTheme("toLight") : tTheme("toDark"),
        icon: isDark ? Sun : Moon,
        run: () => {
          close();
          applyTheme(isDark ? "light" : "dark");
        },
      },
    ];
  }, [
    isDark,
    onOpenChange,
    rawLocale,
    router,
    t,
    tAccount,
    tAudit,
    tLang,
    tNav,
    tTheme,
  ]);

  const filtered = useMemo(() => {
    const q = query.trim().toLocaleLowerCase();
    return q
      ? entries.filter((e) => e.label.toLocaleLowerCase().includes(q))
      : entries;
  }, [entries, query]);

  useEffect(() => {
    setActive((i) => Math.min(i, Math.max(filtered.length - 1, 0)));
  }, [filtered.length]);

  useEffect(() => {
    listRef.current
      ?.querySelector<HTMLElement>(`[data-index="${active}"]`)
      ?.scrollIntoView({ block: "nearest" });
  }, [active]);

  function onKeyDown(event: React.KeyboardEvent<HTMLInputElement>) {
    if (filtered.length === 0) return;
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActive((i) => (i + 1) % filtered.length);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive((i) => (i - 1 + filtered.length) % filtered.length);
    } else if (event.key === "Home") {
      event.preventDefault();
      setActive(0);
    } else if (event.key === "End") {
      event.preventDefault();
      setActive(filtered.length - 1);
    } else if (event.key === "Enter") {
      event.preventDefault();
      filtered[active]?.run();
    }
  }

  const listId = `${ids}-list`;
  const optionId = (i: number) => `${ids}-opt-${i}`;
  const groups: Array<Entry["group"]> = ["pages", "actions"];

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogPortal>
        <DialogOverlay />
        <DialogPrimitive.Content
          className="fixed top-[12vh] left-1/2 z-50 flex max-h-[70dvh] w-[calc(100%-2rem)] max-w-[560px] -translate-x-1/2 flex-col overflow-hidden rounded-2xl border border-border-strong bg-popover text-popover-foreground outline-hidden"
          onOpenAutoFocus={(e) => {
            e.preventDefault();
            document.getElementById(`${ids}-input`)?.focus();
          }}
        >
          <DialogTitle className="sr-only">{t("title")}</DialogTitle>
          <DialogDescription className="sr-only">
            {t("description")}
          </DialogDescription>
          <div className="flex items-center gap-2 border-b border-neutral-stroke2 px-3">
            <Search
              aria-hidden
              strokeWidth={ICON_STROKE}
              className="size-5 shrink-0 text-neutral-fg3"
            />
            <input
              id={`${ids}-input`}
              role="combobox"
              aria-expanded
              aria-controls={listId}
              aria-autocomplete="list"
              aria-activedescendant={
                filtered.length > 0 ? optionId(active) : undefined
              }
              aria-label={t("placeholder")}
              autoComplete="off"
              spellCheck={false}
              value={query}
              placeholder={t("placeholder")}
              onChange={(e) => {
                setQuery(e.target.value);
                setActive(0);
              }}
              onKeyDown={onKeyDown}
              className="h-12 min-w-0 flex-1 bg-transparent text-body text-neutral-fg1 outline-hidden placeholder:text-neutral-fg3"
            />
            <DialogPrimitive.Close
              aria-label={t("close")}
              className="inline-flex size-11 shrink-0 items-center justify-center rounded-md text-neutral-fg2 outline-hidden focus-ring hover:bg-subtle-hover hover:text-neutral-fg1 active:bg-subtle-pressed"
            >
              <X aria-hidden strokeWidth={ICON_STROKE} className="size-5" />
            </DialogPrimitive.Close>
          </div>

          {filtered.length === 0 ? (
            <p className="px-4 py-6 text-center text-body text-neutral-fg2">
              {t("empty")}
            </p>
          ) : (
            <ul
              ref={listRef}
              id={listId}
              role="listbox"
              aria-label={t("resultsLabel")}
              className="scrollbar-thin overflow-y-auto p-2"
            >
              {groups.map((group) => {
                const items = filtered
                  .map((entry, index) => ({ entry, index }))
                  .filter(({ entry }) => entry.group === group);
                if (items.length === 0) return null;
                const headingId = `${ids}-${group}`;
                return (
                  <li key={group} role="presentation">
                    <p
                      id={headingId}
                      className="px-3 pt-2 pb-1 text-caption font-semibold text-neutral-fg3"
                    >
                      {group === "pages" ? t("groupPages") : t("groupActions")}
                    </p>
                    <ul role="group" aria-labelledby={headingId}>
                      {items.map(({ entry, index }) => {
                        const Icon = entry.icon;
                        const selected = index === active;
                        return (
                          <li
                            key={entry.id}
                            id={optionId(index)}
                            role="option"
                            aria-selected={selected}
                            data-index={index}
                            onMouseMove={() => setActive(index)}
                            onClick={() => entry.run()}
                            className={cn(
                              "flex h-11 cursor-pointer items-center gap-3 rounded-md px-3 text-body transition-colors duration-150 ease-jr motion-reduce:transition-none",
                              selected
                                ? "bg-brand-subtle font-semibold text-brand-subtle-foreground"
                                : "text-neutral-fg1",
                            )}
                          >
                            <Icon
                              aria-hidden
                              strokeWidth={ICON_STROKE}
                              className="size-5 shrink-0"
                            />
                            <span className="min-w-0 flex-1 truncate">
                              {entry.label}
                            </span>
                            {selected ? (
                              <CornerDownLeft
                                aria-hidden
                                strokeWidth={ICON_STROKE}
                                className="size-4 shrink-0"
                              />
                            ) : null}
                          </li>
                        );
                      })}
                    </ul>
                  </li>
                );
              })}
            </ul>
          )}
        </DialogPrimitive.Content>
      </DialogPortal>
    </Dialog>
  );
}
