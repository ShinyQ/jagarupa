"""Plan pre-check: G1 input gate and rules pre-check per item (feature 014, research R10, T039).

Runs the 001/006 G1 gate over each item's free text (facts, claims, key message, promo headline,
occasion label) and the rules pre-check hook (008 fills it; 006 seeds must-refuse claims) with the
tenant's brand. Only items whose brief changed since the last check are re-checked (brief hash).
Findings are stored on the item as rule ids, severities and pack versions (never free text).
Any gate or rules failure fails closed with `PLAN_PRECHECK_UNAVAILABLE`. Admission re-checks at
run start (FR-025), so packs that change later still apply.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from app.campaign import admission, hooks
from app.campaign.models import CampaignBrief
from app.core.errors import JrError
from app.core.ids import iso
from app.guardrails.input_gate import GateInput, run_gate
from app.planner.briefs import brief_hash
from app.runs.kinds.base import get_kind

if TYPE_CHECKING:
    from app.planner.core import PlannerCore
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

CHECKED_STATES = frozenset({"draft", "scheduled", "waiting_credits", "needs_attention", "missed"})


def _finding(f: Any, brand: Any) -> dict[str, Any] | None:
    if f.severity not in ("BLOCKER", "MAJOR", "MINOR"):
        return None
    out: dict[str, Any] = {"ruleId": f.ruleId, "severity": f.severity}
    pack_id, pack_version = getattr(f, "packId", None), getattr(f, "packVersion", None)
    pack = (f.params or {}).get("packVersion") if f.params else None
    if pack_id and pack_version is not None:
        out["packVersion"] = f"{str(pack_id).lower()}@{int(pack_version)}"
    elif isinstance(pack, str):
        out["packVersion"] = pack
    elif brand is not None and brand.rules_packs:
        first = brand.rules_packs[0]
        if first.get("packId") and first.get("version") is not None:
            out["packVersion"] = f"{first['packId']}@{first['version']}"
    hint = getattr(f, "fixHintKey", None) or f.messageKey
    if hint:
        out["fixHintKey"] = str(hint)[:120]
    return out


async def check_item(core: PlannerCore, ctx: TenantContext, item: dict[str, Any]) -> None:
    """Refresh `findings`, `precheck` and G1/rules attention of one item in place."""
    brief = CampaignBrief.model_validate(item["brief"])
    kind = get_kind("campaign")
    decision = await run_gate(
        core.gate,
        GateInput(
            tenant_id=ctx.tenant_id,
            user_id=ctx.user_id,
            run_kind="campaign",
            text_fields=kind.gate_text(brief),
            locale=ctx.tenant.settings.locale,
        ),
        core.settings.g1_timeout_seconds,
    )
    if decision.error:
        raise JrError("PLAN_PRECHECK_UNAVAILABLE")
    try:
        brand = await hooks.get("brand_knowledge").resolve(ctx, brief.productSkuClusterId)
    except JrError as exc:
        if exc.code != "BRAND_KIT_NONE":
            raise
        brand = None
    try:
        findings = await admission.run_precheck(ctx, brief, brand)
    except JrError:
        raise
    except Exception as exc:  # noqa: BLE001 - fail closed (FR-025)
        logger.warning("planner rules pre-check failed: %s", type(exc).__name__)
        raise JrError("PLAN_PRECHECK_UNAVAILABLE") from exc
    stored = [x for x in (_finding(f, brand) for f in findings) if x is not None][:20]
    item["findings"] = stored
    item["precheck"] = {
        "briefHash": brief_hash(item["brief"]),
        "g1": "allow" if decision.allow else "block",
        "reasonCode": None if decision.allow else decision.reason_code,
        "checkedAt": iso(),
    }
    attention = item.get("attention") or {}
    if attention.get("code") in ("G1_BLOCKED", "RULES_BLOCKER", "RULES_MAJOR_UNCONFIRMED"):
        item.pop("attention", None)
    if not decision.allow:
        item["attention"] = {"code": "G1_BLOCKED"}
        await core.audit.record(
            ctx,
            "g1.blocked",
            target=f"plan_item:{item['itemId']}",
            after={"reasonCode": decision.reason_code, "gateVersion": decision.gate_version},
        )
    elif brand is None:
        item["attention"] = {"code": "BRAND_KIT_NONE"}


def needs_check(item: dict[str, Any]) -> bool:
    if item.get("state") not in CHECKED_STATES:
        return False
    stored = item.get("precheck") or {}
    return stored.get("briefHash") != brief_hash(item["brief"])


async def precheck_plan(core: PlannerCore, ctx: TenantContext, doc: dict[str, Any]) -> int:
    """Check every item whose brief changed; returns the number checked."""
    ctx.require("runs.start")
    checked = 0
    for item in doc.get("items", []):
        if needs_check(item):
            await check_item(core, ctx, item)
            checked += 1
    return checked


def blockers(item: dict[str, Any]) -> list[dict[str, Any]]:
    return [f for f in item.get("findings") or [] if f["severity"] == "BLOCKER"]


def unconfirmed_majors(item: dict[str, Any]) -> list[str]:
    confirmed = set(item.get("confirmedMajorRuleIds") or [])
    majors = [f["ruleId"] for f in item.get("findings") or [] if f["severity"] == "MAJOR"]
    return [r for r in dict.fromkeys(majors) if r not in confirmed]
