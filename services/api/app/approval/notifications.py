"""Owner notifications (T058, FR-033, FR-034, research R12).

"Promo siap dicek" for the owner when a result is ready for approval. Best effort with one retry;
never fails the save hook. Notifications carry only an i18n title key, ids and short params
(product name), never notes, reasons or finding text; listed for 90 days, latest 50.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from app.core.ids import iso, ulid, utcnow

if TYPE_CHECKING:
    from app.approval.repository import ApprovalRepository
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

LIST_DAYS = 90
LIST_MAX = 50


def view(doc: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {
        "notificationId": doc["id"],
        "kind": doc["kind"],
        "titleKey": doc["titleKey"],
        "createdAt": doc["createdAt"],
        "read": doc.get("readAt") is not None,
    }
    for key in ("approvalId", "runId", "planId", "momentId"):
        if doc.get(key):
            out[key] = doc[key]
    if doc.get("params"):
        out["params"] = doc["params"]
    return out


class Notifications:
    def __init__(self, repo: ApprovalRepository) -> None:
        self.repo = repo

    async def ready_for_approval(
        self,
        ctx: TenantContext,
        recipient_id: str,
        approval_id: str,
        run_id: str,
        product: str | None,
    ) -> None:
        doc: dict[str, Any] = {
            "id": f"n-{ulid()}",
            "recipientId": recipient_id,
            "kind": "ready_for_approval",
            "approvalId": approval_id,
            "runId": run_id,
            "titleKey": "notifications.ready_for_approval",
            "params": {"product": product[:80]} if product else {},
            "createdAt": iso(),
            "readAt": None,
        }
        for attempt in range(2):
            try:
                await self.repo.put_notification(ctx, doc)
                return
            except Exception:  # noqa: BLE001 - best effort, one retry
                if attempt:
                    logger.warning("notification write failed for %s", approval_id)

    async def list(self, ctx: TenantContext) -> dict[str, Any]:
        since = iso(utcnow() - timedelta(days=LIST_DAYS))
        docs = await self.repo.list_notifications(ctx, ctx.user_id, since)
        items = [view(d) for d in docs[:LIST_MAX]]
        return {"unread": sum(1 for d in docs if d.get("readAt") is None), "items": items}

    async def summary(self, ctx: TenantContext) -> dict[str, Any]:
        full = await self.list(ctx)
        return {"unread": full["unread"], "items": []}

    async def mark_read(self, ctx: TenantContext, ids: list[str] | None, all_: bool) -> int:
        since = iso(utcnow() - timedelta(days=LIST_DAYS))
        docs = await self.repo.list_notifications(ctx, ctx.user_id, since)
        wanted = set(ids or [])
        now = iso()
        changed = 0
        for doc in docs:
            if doc.get("readAt") is not None:
                continue
            if all_ or doc["id"] in wanted:
                await self.repo.put_notification(ctx, {**doc, "readAt": now})
                changed += 1
        return changed
