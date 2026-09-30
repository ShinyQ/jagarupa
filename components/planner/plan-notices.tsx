"use client";

import { Info } from "lucide-react";

import { MessageBar } from "@/components/ui/message-bar";
import { formatPlanDateTime } from "@/lib/planner/format";
import type { PlannerTimeZone, PlanNotice } from "@/lib/types/planner";

import { usePlannerText } from "./use-planner-text";

const MAX_NOTICES = 5;

/** Latest plan notices (moment date updated, look changed, ...), newest first. */
export function PlanNotices({ notices, timeZone }: { notices: PlanNotice[]; timeZone?: PlannerTimeZone }) {
  const { t, locale, notice } = usePlannerText();
  if (notices.length === 0) return null;
  const latest = [...notices].sort((a, b) => b.at.localeCompare(a.at)).slice(0, MAX_NOTICES);
  return (
    <MessageBar intent="info" icon={<Info />} title={t("detail.noticesTitle")} layout="multiline">
      <ul className="flex flex-col gap-1">
        {latest.map((item, index) => (
          <li key={`${item.code}:${item.at}:${index}`}>
            {notice(item.code)}{" "}
            <span className="text-caption text-neutral-fg3">{formatPlanDateTime(item.at, locale, timeZone)}</span>
          </li>
        ))}
      </ul>
    </MessageBar>
  );
}
