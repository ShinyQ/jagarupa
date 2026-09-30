"""Pre-check refusal audit (T023, research R5, FR-017, FR-050).

When a BLOCKER pre-check finding refuses a campaign admission, the refusal leaves a durable
`rules.precheck_refused` audit entry with rule ids, severities and pack versions only (never text,
field values or messages), so the dashboard can count refusals and their top rules.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from app.health.query import RULE_ID_RE

if TYPE_CHECKING:
    from app.tenancy.audit import AuditWriter
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)
ACTION = "rules.precheck_refused"


def refusal_after(findings: list[Any]) -> dict[str, Any] | None:
    blockers = [f for f in findings if getattr(f, "severity", None) == "BLOCKER"]
    rule_ids = list(
        dict.fromkeys(
            str(f.ruleId) for f in blockers if RULE_ID_RE.match(str(getattr(f, "ruleId", "")))
        )
    )
    if not rule_ids:
        return None
    packs: list[str] = []
    for finding in blockers:
        pack_id = getattr(finding, "packId", None)
        version = getattr(finding, "packVersion", None)
        if pack_id and version is not None:
            packs.append(f"{str(pack_id).lower()}@{int(version)}")
    return {
        "ruleIds": rule_ids,
        "severities": ["BLOCKER"] * len(rule_ids),
        "packVersions": list(dict.fromkeys(packs)),
        "stage": "precheck",
    }


class PrecheckRefusalAudit:
    def __init__(self, audit: AuditWriter) -> None:
        self._audit = audit

    async def record(self, ctx: TenantContext, findings: list[Any]) -> None:
        after = refusal_after(findings)
        if after is None:
            return
        try:
            await self._audit.record(ctx, ACTION, target="campaign", after=after)
        except Exception:  # noqa: BLE001 - the refusal itself must still reach the seller
            logger.warning("precheck refusal audit failed")
