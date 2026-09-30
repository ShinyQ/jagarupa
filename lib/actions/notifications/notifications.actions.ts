"use server";

import { ActionError, type ActionResult } from "@/lib/actions/action-result";
import { JSON_HEADERS } from "@/lib/actions/campaign/campaign.service";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";
import {
  APPROVAL_LIMITS,
  type MarkNotificationsRead,
  NOTIFICATION_ID_PATTERN,
  type NotificationList,
  type NotificationSummary,
} from "@/lib/types/approval";

/** Unread count only, for the app bar bell (polled every 5 s while visible, FR-034). */
export async function getNotificationSummary(): Promise<ActionResult<NotificationSummary>> {
  return withActionResult(async () => {
    const list = await apiJson<NotificationList>("/api/v1/notifications?summaryOnly=true");
    return { unread: list.unread };
  });
}

/** Latest 50 notifications of the caller in the active tenant with unread state. */
export async function listNotifications(): Promise<ActionResult<NotificationList>> {
  return withActionResult(async () =>
    apiJson<NotificationList>("/api/v1/notifications?summaryOnly=false"),
  );
}

/** Mark one, several or all notifications read. */
export async function markNotificationsRead(
  input: MarkNotificationsRead,
): Promise<ActionResult<null>> {
  return withActionResult(async () => {
    let body: MarkNotificationsRead;
    if (input && "all" in input && input.all === true) {
      body = { all: true };
    } else if (input && "ids" in input && Array.isArray(input.ids)) {
      const ids = [...new Set(input.ids)];
      if (
        ids.length === 0 ||
        ids.length > APPROVAL_LIMITS.notificationIds.maxItems ||
        ids.some((id) => typeof id !== "string" || !NOTIFICATION_ID_PATTERN.test(id))
      ) {
        throw new ActionError("VALIDATION_ERROR", "Invalid notification ids", { field: "ids" });
      }
      body = { ids };
    } else {
      throw new ActionError("VALIDATION_ERROR", "Invalid notification ids", { field: "ids" });
    }
    await apiJson<void>("/api/v1/notifications/read", {
      method: "POST",
      headers: JSON_HEADERS,
      body: JSON.stringify(body),
    });
    return null;
  });
}
