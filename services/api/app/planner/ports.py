"""Planner ports: interfaces later features fill without editing the planner (feature 014).

Like `app.campaign.hooks`, each port has a default that keeps the planner correct before the
owning feature merges; defaults never fake a result:

- `notifications` (010 `NotificationService`): `NullNotifications` records nothing until 010
  delivers in-app reminders;
- `approvals` (010 approval requests): `ResultApprovals` reads the 006 `campaign_result.approval`;
- `style_refs` (011 style memory): `NoStyleRefs` proposes nothing and keeps only the tenant's own
  library assets;
- `fingerprints` (007 output fingerprints): `NoFingerprints` gives no embedding; the series check
  computes pHash locally.

Register with `ports.register(name, impl)`; tests call `ports.reset()`.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from app.campaign.deps import CampaignDeps
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

NOTIFICATION_KINDS = frozenset({"moment_upcoming", "plan_items_waiting", "plan_item_attention"})


class NotificationPort(Protocol):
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
        """Create the in-app notification once (deterministic id); True when newly created.
        Params carry counts, dates, days left and i18n keys only (never custom names)."""


class ApprovalPort(Protocol):
    async def state(self, ctx: TenantContext, run_id: str) -> tuple[str | None, str | None]:
        """(approvalId or None, state) of the run's result: `pending`, `approved`,
        `changes_requested`, or None when no result exists."""


class StyleRefPort(Protocol):
    async def propose(
        self, ctx: TenantContext, brand_id: str, preset_id: str, limit: int = 2
    ) -> list[str]:
        """Up to `limit` approved style reference asset ids for the series look."""

    async def keep_valid(self, ctx: TenantContext, asset_ids: list[str]) -> list[str]:
        """Subset of `asset_ids` still usable as references (tenant owned, approved)."""


class FingerprintPort(Protocol):
    async def get(
        self, ctx: TenantContext, run_id: str, candidate_id: str
    ) -> tuple[list[float] | None, str | None]:
        """(embedding, pHash hex) of a candidate, either may be None."""


class NullNotifications:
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
        del ctx, params, plan_id, moment_id, item_id
        if kind not in NOTIFICATION_KINDS:
            raise ValueError(f"unknown planner notification kind {kind!r}")
        logger.debug(
            "planner notification %s (%s) not delivered: 010 not wired", kind, notification_id
        )
        return False


class ResultApprovals:
    """Approval state from the 006 `campaign_result` document until 010 registers its port."""

    STATES = {
        "pending_approval": "pending",
        "pending": "pending",
        "approved": "approved",
        "changes_requested": "changes_requested",
    }

    def __init__(self, deps: CampaignDeps | None) -> None:
        self.deps = deps

    async def state(self, ctx: TenantContext, run_id: str) -> tuple[str | None, str | None]:
        if self.deps is None:
            return None, None
        docs = await self.deps.repo.list_run_docs(ctx, run_id, "campaign_result")
        if not docs:
            return None, None
        approval = docs[0].get("approval")
        if isinstance(approval, dict):
            approval_id = approval.get("approvalId")
            state = approval.get("state")
        else:
            approval_id, state = None, approval
        # `not_applicable` (nothing saved) has no approval state.
        return approval_id, self.STATES.get(str(state or ""))


class NoStyleRefs:
    def __init__(self, deps: CampaignDeps | None) -> None:
        self.deps = deps

    async def propose(
        self, ctx: TenantContext, brand_id: str, preset_id: str, limit: int = 2
    ) -> list[str]:
        del ctx, brand_id, preset_id, limit
        return []

    async def keep_valid(self, ctx: TenantContext, asset_ids: list[str]) -> list[str]:
        if self.deps is None or not asset_ids:
            return []
        from app.campaign.admission import owned_asset

        return [a for a in asset_ids if await owned_asset(self.deps, ctx, a) is not None]


class CampaignLibraryStyleRefs:
    """011 adapter: approved campaign assets of the brand (newest first) and the 011 admission
    pin check (`validate_pins`), so the planner pre-filters refs admission would refuse."""

    def __init__(self, library: Any) -> None:
        self.library = library

    async def propose(
        self, ctx: TenantContext, brand_id: str, preset_id: str, limit: int = 2
    ) -> list[str]:
        del preset_id
        records = await self.library.repo.list_approved(ctx, brand_id=brand_id)
        records = [r for r in records if r.get("approvedAt")]
        records.sort(key=lambda r: str(r.get("approvedAt")), reverse=True)
        return [r["id"] for r in records[:limit]]

    async def keep_valid(self, ctx: TenantContext, asset_ids: list[str]) -> list[str]:
        from app.core.errors import JrError

        kept = []
        for asset_id in asset_ids:
            try:
                await self.library.validate_pins(ctx, [asset_id], None)
            except JrError:
                continue
            kept.append(asset_id)
        return kept


class NoFingerprints:
    async def get(
        self, ctx: TenantContext, run_id: str, candidate_id: str
    ) -> tuple[list[float] | None, str | None]:
        del ctx, run_id, candidate_id
        return None, None


_registry: dict[str, Any] = {}
NAMES = ("notifications", "approvals", "style_refs", "fingerprints")


def register(name: str, impl: Any) -> None:
    if name not in NAMES:
        raise ValueError(f"unknown planner port {name!r}")
    _registry[name] = impl


def get(name: str) -> Any:
    if name not in _registry:
        raise LookupError(f"planner port {name!r} not registered")
    return _registry[name]


def install_defaults(deps: CampaignDeps | None) -> None:
    """Register defaults for ports no feature has registered yet."""
    defaults = {
        "notifications": NullNotifications(),
        "approvals": ResultApprovals(deps),
        "style_refs": NoStyleRefs(deps),
        "fingerprints": NoFingerprints(),
    }
    for name, impl in defaults.items():
        _registry.setdefault(name, impl)


def reset() -> None:
    _registry.clear()
