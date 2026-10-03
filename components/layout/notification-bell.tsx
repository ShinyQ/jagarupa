"use client";

import {
  useCallback,
  useEffect,
  useId,
  useRef,
  useState,
  useTransition,
} from "react";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { Bell, Check, CheckCheck } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";

import { AppBarButton } from "@/components/layout/app-bar-button";
import { Button } from "@/components/ui/button";
import {
  getNotificationSummary,
  listNotifications,
  markNotificationsRead,
} from "@/lib/actions/notifications/notifications.actions";
import { formatDateTime } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import { PLANNER_HREF, studioRunHref } from "@/lib/nav/seller-menu";
import type { AppNotification } from "@/lib/types/approval";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const POLL_MS = 5_000;

function scalarParams(
  params: AppNotification["params"],
): Record<string, string | number> {
  return { ...(params ?? {}) };
}

/**
 * Header and rail bell (010 FR-033, FR-034, T060): polls the unread count
 * every 5 s while the page and the bell are visible (the shell mounts one in
 * the mobile header and one in the desktop rail; only the shown one polls),
 * lists the latest 50 with unread state, marks one or all read and links to
 * the result. Titles, states and links only.
 */
export function NotificationBell({
  tone = "header",
  placement = "bottom-end",
}: {
  tone?: "header" | "rail";
  /** `bottom-end` drops below the bell; `right-start` opens beside the rail. */
  placement?: "bottom-end" | "right-start";
} = {}) {
  const t = useTranslations("notifications");
  const tAll = useTranslations();
  const rawLocale = useLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;
  const pathname = usePathname();
  const panelId = useId();
  const rootRef = useRef<HTMLDivElement>(null);
  const [open, setOpen] = useState(false);
  const [unread, setUnread] = useState(0);
  const [items, setItems] = useState<AppNotification[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [pending, startTransition] = useTransition();

  const refreshSummary = useCallback(async () => {
    if (rootRef.current && rootRef.current.getClientRects().length === 0)
      return;
    const result = await getNotificationSummary();
    if (result.ok) setUnread(result.data.unread);
  }, []);

  const loadList = useCallback(async () => {
    const result = await listNotifications();
    if (result.ok) {
      setItems(result.data.items);
      setUnread(result.data.unread);
      setFailed(false);
    } else {
      setFailed(true);
    }
  }, []);

  useEffect(() => {
    let timer: ReturnType<typeof setInterval> | undefined;
    const start = () => {
      if (timer) return;
      void refreshSummary();
      timer = setInterval(() => void refreshSummary(), POLL_MS);
    };
    const stop = () => {
      if (timer) clearInterval(timer);
      timer = undefined;
    };
    const onVisibility = () =>
      document.visibilityState === "visible" ? start() : stop();
    onVisibility();
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      stop();
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [refreshSummary]);

  useEffect(() => {
    if (open) void loadList();
  }, [open, loadList]);

  useEffect(() => {
    setOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!open) return;
    const onPointer = (e: MouseEvent) => {
      if (rootRef.current && !rootRef.current.contains(e.target as Node))
        setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    document.addEventListener("mousedown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  function markRead(ids: string[] | "all") {
    setItems((current) =>
      current
        ? current.map((n) =>
            ids === "all" || ids.includes(n.notificationId)
              ? { ...n, read: true }
              : n,
          )
        : current,
    );
    setUnread((count) => (ids === "all" ? 0 : Math.max(0, count - ids.length)));
    startTransition(async () => {
      await markNotificationsRead(ids === "all" ? { all: true } : { ids });
      await refreshSummary();
    });
  }

  function title(n: AppNotification): string {
    const key =
      n.titleKey.startsWith("notifications.") && tAll.has(n.titleKey)
        ? n.titleKey
        : "notifications.ready_for_approval";
    try {
      const params = scalarParams(n.params);
      const momentKey = n.params?.momentNameKey;
      if (typeof momentKey === "string" && tAll.has(momentKey))
        params.moment = tAll(momentKey);
      return tAll(key, params);
    } catch {
      return t("ready_for_approval");
    }
  }

  const product = (n: AppNotification) =>
    typeof n.params?.product === "string" ||
    typeof n.params?.product === "number"
      ? n.params.product
      : null;

  return (
    <div ref={rootRef} className="relative">
      <AppBarButton
        tone={tone}
        aria-label={
          unread > 0 ? t("openWithUnread", { count: unread }) : t("open")
        }
        aria-expanded={open}
        aria-controls={open ? panelId : undefined}
        onClick={() => setOpen((v) => !v)}
        data-testid="notification-bell"
      >
        <Bell aria-hidden strokeWidth={ICON_STROKE} />
        {unread > 0 ? (
          <span
            aria-hidden
            className={cn(
              "absolute top-1 right-1 flex h-4 min-w-4 items-center justify-center rounded-full border bg-primary px-1 text-[10px] leading-none font-bold text-primary-foreground tabular-nums",
              tone === "rail" ? "border-nav-bg" : "border-card dark:border-canvas",
            )}
          >
            {unread > 99 ? t("badgeOverflow") : unread}
          </span>
        ) : null}
      </AppBarButton>
      {open ? (
        <div
          id={panelId}
          role="dialog"
          aria-label={t("title")}
          className={cn(
            "absolute z-50 flex max-h-[min(70dvh,32rem)] w-[min(22rem,calc(100vw-1rem))] flex-col overflow-hidden rounded-lg border border-border-strong bg-popover text-popover-foreground",
            placement === "right-start"
              ? "top-0 left-full ml-3"
              : "top-full right-0 mt-1",
          )}
        >
          <div className="flex items-center justify-between gap-2 border-b border-neutral-stroke2 px-3 py-2">
            <p className="text-body font-semibold text-neutral-fg1">
              {t("title")}
            </p>
            <Button
              type="button"
              variant="subtle"
              size="sm"
              disabled={unread === 0 || pending}
              onClick={() => markRead("all")}
            >
              <CheckCheck aria-hidden />
              {t("markAll")}
            </Button>
          </div>
          <div className="min-h-0 flex-1 scrollbar-thin overflow-y-auto">
            {items === null ? (
              <p role="status" className="p-3 text-caption text-neutral-fg3">
                {failed ? t("loadError") : tAll("common.loading")}
              </p>
            ) : items.length === 0 ? (
              <p className="p-3 text-caption text-neutral-fg3">{t("empty")}</p>
            ) : (
              <ul className="divide-y divide-neutral-stroke2">
                {items.map((n) => {
                  const name = product(n);
                  return (
                    <li
                      key={n.notificationId}
                      className={cn(
                        "flex items-start gap-2 px-3 py-2",
                        !n.read && "bg-brand-subtle",
                      )}
                    >
                      <span
                        aria-hidden
                        className={cn(
                          "mt-2 size-2 shrink-0 rounded-full",
                          n.read ? "bg-transparent" : "bg-primary",
                        )}
                      />
                      {n.runId || n.planId ? (
                        <Link
                          href={
                            n.runId
                              ? studioRunHref(n.runId)
                              : `${PLANNER_HREF}/${encodeURIComponent(n.planId ?? "")}`
                          }
                          onClick={() => {
                            if (!n.read) markRead([n.notificationId]);
                          }}
                          className="flex min-h-11 min-w-0 flex-1 flex-col justify-center rounded-sm outline-hidden focus-ring"
                        >
                          <NotificationText
                            title={title(n)}
                            body={
                              name !== null
                                ? t("readyBody", { product: name })
                                : null
                            }
                            time={formatDateTime(n.createdAt, locale)}
                            unread={!n.read}
                          />
                        </Link>
                      ) : (
                        <div className="flex min-h-11 min-w-0 flex-1 flex-col justify-center">
                          <NotificationText
                            title={title(n)}
                            body={
                              name !== null
                                ? t("readyBody", { product: name })
                                : null
                            }
                            time={formatDateTime(n.createdAt, locale)}
                            unread={!n.read}
                          />
                        </div>
                      )}
                      {!n.read ? (
                        <Button
                          type="button"
                          variant="subtle"
                          size="icon"
                          className="mt-1.5 shrink-0"
                          aria-label={t("markRead")}
                          disabled={pending}
                          onClick={() => markRead([n.notificationId])}
                        >
                          <Check aria-hidden />
                        </Button>
                      ) : null}
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}

function NotificationText({
  title,
  body,
  time,
  unread,
}: {
  title: string;
  body: string | null;
  time: string;
  unread: boolean;
}) {
  return (
    <>
      <span
        className={cn(
          "block truncate text-body text-neutral-fg1",
          unread && "font-semibold",
        )}
      >
        {title}
      </span>
      {body ? (
        <span className="block truncate text-caption text-neutral-fg2">
          {body}
        </span>
      ) : null}
      <span className="block text-caption text-neutral-fg3 tabular-nums">
        {time}
      </span>
    </>
  );
}
