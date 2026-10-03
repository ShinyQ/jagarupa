"use client";

import Link from "next/link";

import { BellRing, ChevronRight } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { PLANNER_HREF } from "@/lib/nav/seller-menu";
import { plannerPlanHref } from "@/lib/planner/routes";
import { daysBetween, formatPlanDate, monthOf } from "@/lib/planner/format";
import { PLAN_ID_PATTERN, PLANNER_NOTIFICATION_KINDS, type PlannerNotification } from "@/lib/types/planner";
import { cn } from "@/lib/utils";

import { usePlannerText } from "./use-planner-text";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const MOMENT_ID = /^[a-z][a-z0-9_]{2,40}$/;
const NAME_KEY = /^moments\.[a-z][a-z0-9_]{2,40}\.name$|^moments\.custom\.name$/;

export function isPlannerNotification(value: { kind?: string } | null | undefined): value is PlannerNotification {
  return !!value?.kind && (PLANNER_NOTIFICATION_KINDS as readonly string[]).includes(value.kind);
}

/** Link target: the calendar with the moment preselected, or the plan. */
export function plannerNotificationHref(notification: PlannerNotification): string {
  if (notification.planId && PLAN_ID_PATTERN.test(notification.planId)) {
    return plannerPlanHref(notification.planId);
  }
  const date = notification.params.date;
  const momentId = notification.momentId;
  if (date && /^\d{4}-\d{2}-\d{2}$/.test(date)) {
    const query = new URLSearchParams({ from: monthOf(date) });
    if (momentId && MOMENT_ID.test(momentId) && momentId !== "custom") query.set("occ", `${momentId}:${date}`);
    return `${PLANNER_HREF}?${query.toString()}`;
  }
  return PLANNER_HREF;
}

/**
 * One 014 notification (moment_upcoming, plan_items_waiting,
 * plan_item_attention) for the 010 notification list to mount. Params carry
 * only an i18n name key, counts, dates, days left and the date status
 * ("perkiraan" when unverified, FR-004), never free text.
 */
export function PlannerNotificationItem({
  notification,
  today,
  className,
}: {
  notification: PlannerNotification;
  today?: string;
  className?: string;
}) {
  const { t, root, locale } = usePlannerText();
  const { params } = notification;
  const nameKey = params.momentNameKey && NAME_KEY.test(params.momentNameKey) ? params.momentNameKey : null;
  const moment = nameKey && root.has(nameKey) ? root(nameKey) : root("moments.custom.name");
  const date = params.date ? formatPlanDate(params.date, locale) : "";
  const daysLeft =
    params.daysLeft ?? (params.date && today ? Math.max(0, daysBetween(today, params.date)) : 0);
  const values = { moment, date, daysLeft, count: params.count ?? 1 };
  const kind = notification.kind;
  return (
    <Link
      href={plannerNotificationHref(notification)}
      className={cn(
        "flex min-h-16 items-start gap-3 rounded-md border border-neutral-stroke2 bg-card px-3 py-2.5 outline-hidden focus-ring hover:bg-subtle-hover active:bg-subtle-pressed",
        notification.read === false && "border-l-2 border-l-primary",
        className,
      )}
    >
      <BellRing aria-hidden strokeWidth={ICON_STROKE} className="mt-0.5 size-5 shrink-0 text-brand-foreground" />
      <span className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="text-body font-semibold text-neutral-fg1">{root(`notifications.planner.${kind}.title`, values)}</span>
        <span className="text-caption text-neutral-fg2">
          {root(`notifications.planner.${kind}.body`, values)}
          {params.dateStatus === "unverified" ? (
            <Badge appearance="tint" color="warning" className="ml-1.5 align-middle">
              {t("estimate.perkiraan")}
            </Badge>
          ) : null}
        </span>
        <span className="text-caption font-semibold text-brand-foreground">
          {root(`notifications.planner.${kind}.action`)}
        </span>
      </span>
      <ChevronRight aria-hidden strokeWidth={ICON_STROKE} className="mt-0.5 size-4 shrink-0 text-neutral-fg3" />
      <span className="sr-only">{t("title")}</span>
    </Link>
  );
}
