"use client";

import { useEffect, useRef, useState } from "react";

import {
  AlertTriangle,
  Bell,
  CheckCircle2,
  Info,
  Rocket,
  X,
  XCircle,
} from "lucide-react";

import { AppBarButton } from "@/components/layout/app-bar-button";
import { cn } from "@/lib/utils";

type NotificationType = "info" | "warning" | "success" | "error";

interface Notification {
  id: string;
  type: NotificationType;
  title: string;
  description: string;
  time: string;
  read: boolean;
}

const initialNotifications: Notification[] = [
  {
    id: "n1",
    type: "warning",
    title: "Rate Limit Warning",
    description:
      "gpt-6-sol usage is approaching the daily rate limit (92% used).",
    time: "5 min ago",
    read: false,
  },
  {
    id: "n2",
    type: "success",
    title: "Model Deployed",
    description:
      "Claude Sonnet 4 endpoint has been successfully deployed to production.",
    time: "22 min ago",
    read: false,
  },
  {
    id: "n3",
    type: "error",
    title: "High Error Rate Detected",
    description: "The /v1/summarize endpoint error rate exceeded 5% threshold.",
    time: "1 hr ago",
    read: false,
  },
  {
    id: "n4",
    type: "info",
    title: "Cost Threshold Alert",
    description: "Monthly spending has reached $1,500 of the $2,000 budget.",
    time: "2 hr ago",
    read: true,
  },
  {
    id: "n5",
    type: "success",
    title: "Batch Job Completed",
    description:
      "Embedding generation for 12,400 documents completed successfully.",
    time: "3 hr ago",
    read: true,
  },
  {
    id: "n6",
    type: "info",
    title: "New Model Available",
    description: "Gemini 2.5 Flash is now available in your model registry.",
    time: "5 hr ago",
    read: true,
  },
];

const typeConfig: Record<
  NotificationType,
  { icon: typeof Info; iconClass: string; bgClass: string }
> = {
  info: {
    icon: Info,
    iconClass: "text-status-info-fg",
    bgClass: "bg-status-info-bg",
  },
  warning: {
    icon: AlertTriangle,
    iconClass: "text-status-warning-fg",
    bgClass: "bg-status-warning-bg",
  },
  success: {
    icon: CheckCircle2,
    iconClass: "text-status-success-fg",
    bgClass: "bg-status-success-bg",
  },
  error: {
    icon: XCircle,
    iconClass: "text-status-danger-fg",
    bgClass: "bg-status-danger-bg",
  },
};

export function NotificationDropdown() {
  const [open, setOpen] = useState(false);
  const [notifications, setNotifications] = useState(initialNotifications);
  const dropdownRef = useRef<HTMLDivElement>(null);

  const unreadCount = notifications.filter((n) => !n.read).length;

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (
        dropdownRef.current &&
        !dropdownRef.current.contains(e.target as Node)
      ) {
        setOpen(false);
      }
    }
    function handleKey(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    if (open) {
      document.addEventListener("mousedown", handleClickOutside);
      document.addEventListener("keydown", handleKey);
    }
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleKey);
    };
  }, [open]);

  const markAllRead = () => {
    setNotifications((prev) => prev.map((n) => ({ ...n, read: true })));
  };

  const dismissNotification = (id: string) => {
    setNotifications((prev) => prev.filter((n) => n.id !== id));
  };

  return (
    <div ref={dropdownRef} className="relative">
      {/* Bell trigger */}
      <AppBarButton
        onClick={() => setOpen((o) => !o)}
        aria-label={
          unreadCount > 0
            ? `Notifications, ${unreadCount} unread`
            : "Notifications"
        }
        aria-expanded={open}
        aria-haspopup="dialog"
        title="Notifications"
      >
        <Bell strokeWidth={1.5} />
        {unreadCount > 0 && (
          <span
            aria-hidden
            className="absolute top-1.5 right-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-appbar-badge-bg px-1 metric text-[10px] leading-none font-semibold text-appbar-badge-fg ring-2 ring-appbar-bg"
          >
            {unreadCount}
          </span>
        )}
      </AppBarButton>

      {/* Dropdown */}
      {open && (
        <div
          role="dialog"
          aria-label="Notifications"
          className="fixed inset-x-2 top-13 z-50 animate-fade-in overflow-hidden rounded-lg border border-border-strong bg-popover text-popover-foreground sm:absolute sm:inset-x-auto sm:top-full sm:right-0 sm:mt-1 sm:w-[360px]"
        >
          {/* Header */}
          <div className="flex h-12 items-center justify-between pr-2 pl-4 hairline-b">
            <div className="flex items-center gap-2">
              <h3 className="text-subtitle">Notifications</h3>
              {unreadCount > 0 && (
                <span className="flex h-5 min-w-5 items-center justify-center rounded-sm bg-brand-subtle px-1.5 metric text-caption font-semibold text-brand-subtle-foreground">
                  {unreadCount}
                </span>
              )}
            </div>
            {unreadCount > 0 && (
              <button
                type="button"
                className="h-8 rounded-md px-2 text-body text-brand-foreground outline-hidden focus-ring transition-colors duration-150 ease-fluent hover:bg-subtle-hover"
                onClick={markAllRead}
              >
                Mark all as read
              </button>
            )}
          </div>

          {/* Notification list */}
          <div className="max-h-[min(60vh,400px)] scrollbar-thin overflow-y-auto">
            {notifications.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-12 text-center">
                <Rocket
                  strokeWidth={1.5}
                  className="mb-2 size-8 text-neutral-fg3"
                />
                <p className="text-body font-semibold text-foreground">
                  All caught up
                </p>
                <p className="text-caption text-muted-foreground">
                  No notifications
                </p>
              </div>
            ) : (
              notifications.map((n) => {
                const cfg = typeConfig[n.type];
                const Icon = cfg.icon;
                return (
                  <div
                    key={n.id}
                    className={cn(
                      "group relative flex gap-3 border-b border-hairline px-4 py-3 transition-colors duration-150 ease-fluent last:border-0 hover:bg-subtle-hover",
                    )}
                  >
                    <div
                      className={cn(
                        "flex size-8 shrink-0 items-center justify-center rounded-md",
                        cfg.bgClass,
                      )}
                    >
                      <Icon
                        strokeWidth={1.5}
                        className={cn("size-4", cfg.iconClass)}
                      />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-start justify-between gap-2">
                        <p
                          className={cn(
                            "text-body",
                            !n.read ? "font-semibold" : "font-normal",
                          )}
                        >
                          {n.title}
                        </p>
                        <button
                          onClick={() => dismissNotification(n.id)}
                          type="button"
                          className="shrink-0 rounded-sm p-0.5 text-neutral-fg3 opacity-0 outline-hidden focus-ring transition-opacity duration-150 group-hover:opacity-100 hover:bg-subtle-hover hover:text-foreground focus-visible:opacity-100"
                          aria-label="Dismiss"
                        >
                          <X strokeWidth={1.5} className="size-4" />
                        </button>
                      </div>
                      <p className="mt-0.5 text-caption text-neutral-fg2">
                        {n.description}
                      </p>
                      <div className="mt-1.5 flex items-center gap-2">
                        <span className="text-caption text-neutral-fg3">
                          {n.time}
                        </span>
                        {!n.read && (
                          <span className="size-1.5 rounded-full bg-primary" />
                        )}
                      </div>
                    </div>
                  </div>
                );
              })
            )}
          </div>

          {/* Footer */}
          {notifications.length > 0 && (
            <div className="p-1 text-center hairline-t">
              <button
                type="button"
                className="h-8 w-full rounded-md text-body text-brand-foreground outline-hidden focus-ring transition-colors duration-150 ease-fluent hover:bg-subtle-hover"
                onClick={() => setOpen(false)}
              >
                View all notifications
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
