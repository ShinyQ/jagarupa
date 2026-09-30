"""Owner notifications (feature 010, FR-033, FR-034). Scoped to the caller in the active tenant."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query, Response

from app.api.deps import ServicesDep
from app.approval.notifications import Notifications
from app.approval.schemas import MarkReadRequest
from app.core.errors import JrError
from app.tenancy.context import TenantCtx

router = APIRouter(tags=["notifications"])


def _notifications(services: Any) -> Notifications:
    slice_ = getattr(services, "approval", None)
    if slice_ is None or slice_.service is None:
        raise JrError("NOT_FOUND")
    return slice_.service.notifications


@router.get(
    "/notifications",
    operation_id="listNotifications",
    summary="Latest 50 notifications of the caller in the active tenant (90 days) plus unread.",
)
async def list_notifications(
    ctx: TenantCtx,
    services: ServicesDep,
    summaryOnly: bool = Query(default=False),  # noqa: N803 - contract name
) -> dict[str, Any]:
    notes = _notifications(services)
    return await (notes.summary(ctx) if summaryOnly else notes.list(ctx))


@router.post(
    "/notifications/read",
    operation_id="markNotificationsRead",
    status_code=204,
    response_class=Response,
    summary="Mark the caller's notifications read (ids or all). Demo allowed.",
)
async def mark_notifications_read(
    body: MarkReadRequest, ctx: TenantCtx, services: ServicesDep
) -> Response:
    await _notifications(services).mark_read(ctx, body.ids, bool(body.all))
    return Response(status_code=204)
