"""010 implementations of the 014 planner ports (`app.planner.ports`).

- `approvals`: the approval request state of a planned run (`pending`, `approved`,
  `changes_requested`; withdrawn requests read as no state).
- `notifications`: planner reminders as in-app notifications for the tenant owner, created once
  per deterministic id (`moment_upcoming`, `plan_items_waiting`, `plan_item_attention`).
Also wraps the 006 `CampaignKind.revision_resolver` so a Studio revision (`revisionOf: ap-...`)
of a planned run resolves to the source run's plan link.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

from app.core.ids import iso

if TYPE_CHECKING:
    from app.approval.repository import ApprovalRepository
    from app.tenancy.context import TenantContext

OWNER_RECIPIENT = "role:owner"
PLANNER_KINDS = frozenset({"moment_upcoming", "plan_items_waiting", "plan_item_attention"})
STATES = {
    "pending_approval": "pending",
    "approved": "approved",
    "changes_requested": "changes_requested",
}


class ApprovalStatePort:
    def __init__(self, repo: ApprovalRepository, campaign_repo: Any = None) -> None:
        self.repo = repo
        self.campaign_repo = campaign_repo

    async def state(self, ctx: TenantContext, run_id: str) -> tuple[str | None, str | None]:
        found = await self.repo.by_run(ctx, run_id)
        if found is None:
            # A saved result without a request (nothing composed, `not_applicable`) is still a
            # finished item the seller can open: `pending` keeps the 014 item `ready`.
            if self.campaign_repo is not None and await self.campaign_repo.list_run_docs(
                ctx, run_id, "campaign_result"
            ):
                return None, "pending"
            return None, None
        request = found[0]
        return request["id"], STATES.get(str(request.get("state")))


class PlannerNotifications:
    def __init__(self, repo: ApprovalRepository) -> None:
        self.repo = repo

    async def create_if_absent(
        self,
        ctx: TenantContext,
        notification_id: str,
        kind: str,
        *,
        params: dict[str, Any],
        plan_id: str | None = None,
        moment_id: str | None = None,
        item_id: str | None = None,
    ) -> bool:
        del item_id
        if kind not in PLANNER_KINDS:
            raise ValueError(f"unknown planner notification kind {kind!r}")
        if await self.repo.get_notification(ctx, notification_id) is not None:
            return False
        doc: dict[str, Any] = {
            "id": notification_id,
            "recipientId": OWNER_RECIPIENT,
            "kind": kind,
            "titleKey": f"notifications.{kind}",
            "params": {k: v for k, v in (params or {}).items() if isinstance(v, str | int | float)},
            "createdAt": iso(),
            "readAt": None,
        }
        if plan_id:
            doc["planId"] = plan_id
        if moment_id:
            doc["momentId"] = str(moment_id)[:80]
        await self.repo.put_notification(ctx, doc)
        return True


def wrap_revision_resolver(kind: Any, repo: ApprovalRepository) -> None:
    """Map `revisionOf: ap-...` to the revised request's run for the 014 resolver."""
    original = getattr(kind, "revision_resolver", None)
    if original is None or getattr(original, "_jr010", False):
        return

    async def resolver(ctx: TenantContext, brief: Any) -> dict | None:
        source = getattr(brief, "revisionOf", None)
        if isinstance(source, str) and source.startswith("ap-"):
            found = await repo.get(ctx, source)
            if found is None:
                return None
            return await original(ctx, SimpleNamespace(revisionOf=found[0]["runId"]))
        return await original(ctx, brief)

    resolver._jr010 = True  # type: ignore[attr-defined]
    kind.revision_resolver = resolver
