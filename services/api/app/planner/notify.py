"""Planner notifications (feature 014, research R14, FR-040 to FR-042).

Deterministic ids (`n-` + base62 of sha256(tenant, kind, key)) make every reminder idempotent
through the notifications port (`create_if_absent`). Params carry i18n keys, dates, counts and days
left only: never custom moment names or brief text (custom moments use the generic key).
"""

from __future__ import annotations

import hashlib
import logging
from typing import TYPE_CHECKING, Any

from app.planner import ports

if TYPE_CHECKING:
    from app.planner.core import PlannerCore
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
GENERIC_CUSTOM_KEY = "moments.custom.name"


def notification_id(tenant_id: str, kind: str, key: str) -> str:
    digest = int.from_bytes(hashlib.sha256(f"{tenant_id}|{kind}|{key}".encode()).digest(), "big")
    out = []
    while digest and len(out) < 24:
        digest, rem = divmod(digest, 62)
        out.append(_ALPHABET[rem])
    return "n-" + "".join(out).ljust(24, "0")


def moment_key(item_or_occ: dict[str, Any]) -> tuple[str, str]:
    """(momentId for the notification, name key) with the generic key for custom moments."""
    moment = item_or_occ.get("momentId")
    if moment:
        return moment, f"moments.{moment}.name"
    return "custom", GENERIC_CUSTOM_KEY


async def send(
    ctx: TenantContext,
    kind: str,
    key: str,
    params: dict[str, Any],
    *,
    plan_id: str | None = None,
    moment_id: str | None = None,
    item_id: str | None = None,
) -> bool:
    try:
        return await ports.get("notifications").create_if_absent(
            ctx,
            notification_id(ctx.tenant_id, kind, key),
            kind,
            params=params,
            plan_id=plan_id,
            moment_id=moment_id,
            item_id=item_id,
        )
    except Exception:  # noqa: BLE001 - a reminder never breaks planning
        logger.warning("planner notification %s failed", kind, exc_info=True)
        return False


async def item_attention(
    core: PlannerCore, ctx: TenantContext, doc: dict[str, Any], item: dict[str, Any]
) -> bool:
    del core
    code = (item.get("attention") or {}).get("code") or "RUN_FAILED"
    moment_id, name_key = moment_key(item)
    return await send(
        ctx,
        "plan_item_attention",
        f"{item['itemId']}:{item.get('state')}:{code}:{len(item.get('attempts') or [])}",
        {
            "momentNameKey": name_key,
            "date": item.get("occurrenceDate"),
            "count": 1,
            "dateStatus": item.get("dateStatus") or "set",
        },
        plan_id=doc["id"],
        moment_id=moment_id,
        item_id=item["itemId"],
    )
