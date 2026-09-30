"""Plan estimate and credit coverage (feature 014, research R9, FR-016 to FR-019, T038).

Each item is priced in process with the 006 quote (005 engine resolution and
`ImageService.estimate`) for its brief (`candidateCount: 1`), with bounded concurrency. Totals
are sums; coverage walks items in dispatch order against the ledger balance. The `estimateKey`
hashes the price table version, the engine resolution and the item briefs: confirm and retry
require the current key (`PLAN_ESTIMATE_STALE`), so no item starts on a cost the owner has not
seen (constitution IX). The estimate is computed on demand and never reserves credits.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from typing import TYPE_CHECKING, Any

from app.campaign import admission, options
from app.campaign.models import CampaignBrief
from app.campaign.profile import resolve_profile
from app.core.errors import JrError
from app.core.ids import iso
from app.planner.briefs import brief_hash

if TYPE_CHECKING:
    from app.planner.core import PlannerCore
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

# Items that will (still) generate count in the totals and the coverage; finished items are
# priced too (listed with `covered: false`) so "Buat ulang" can show and confirm its cost.
PRICED_STATES = frozenset({"draft", "scheduled", "waiting_credits", "needs_attention", "missed"})
RECREATE_STATES = frozenset({"ready", "approved", "changes_requested"})
ENGINE_CODES = frozenset({"ENGINE_NOT_ALLOWED", "ENGINE_UNAVAILABLE"})


def dispatch_order(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Order in which the dispatcher starts items: start mode now, latest start, moment date."""

    def key(pair: tuple[int, dict[str, Any]]) -> tuple[int, str, str, int]:
        index, item = pair
        window = item.get("window") or {}
        return (
            0 if item.get("startMode") == "now" else 1,
            window.get("latestStart", "9999-12-31"),
            item.get("occurrenceDate", "9999-12-31"),
            index,
        )

    return [item for _, item in sorted(enumerate(items), key=key)]


async def item_quote(
    core: PlannerCore, ctx: TenantContext, brief: dict[str, Any], profile: Any
) -> dict[str, Any]:
    """{maxCredits, typicalIdr, typicalUsd, perkiraan, engine, priceTableVersion} or
    {unavailableReason}."""
    deps = core.campaign
    assert deps is not None
    try:
        model = CampaignBrief.model_validate(brief)
        quote = await admission.quote(deps, ctx, model, profile)
    except JrError as exc:
        reason = "IMAGE_ENGINE_UNAVAILABLE" if exc.code in ENGINE_CODES else "ESTIMATE_UNAVAILABLE"
        return {"unavailableReason": reason}
    except Exception:  # noqa: BLE001 - one unpriceable item must not break the whole plan view
        logger.warning("planner item estimate failed", exc_info=True)
        return {"unavailableReason": "ESTIMATE_UNAVAILABLE"}
    base = deps.runs.platform.price("campaign")
    if quote.skips_generation or not quote.estimates:
        return {
            "maxCredits": base,
            "typicalIdr": 0,
            "typicalUsd": 0.0,
            "perkiraan": False,
            "engine": None,
            "priceTableVersion": None,
        }
    est = quote.estimates[0]
    return {
        "maxCredits": base + int(est.get("credits", 0)),
        "typicalIdr": int(est.get("idr", 0)),
        "typicalUsd": round(float(est.get("usd", 0.0)), 4),
        "perkiraan": bool(est.get("approximate", False)),
        "engine": quote.engine_id,
        "priceTableVersion": est.get("priceTableVersion"),
    }


async def estimate_plan(
    core: PlannerCore, ctx: TenantContext, doc: dict[str, Any]
) -> dict[str, Any]:
    """`plan-estimate.v1` for the plan's items that will still generate."""
    ctx.require("runs.start")
    deps = core.campaign
    if deps is None or deps.images is None:
        raise JrError("PLAN_ESTIMATE_UNAVAILABLE")
    brand = await options.brand_or_none(ctx)
    profile = admission.profile_for(resolve_profile(None), brand)
    items = dispatch_order(
        [i for i in doc.get("items", []) if i.get("state") in PRICED_STATES | RECREATE_STATES]
    )
    limit = asyncio.Semaphore(max(1, core.config.estimate.concurrency))

    async def one(item: dict[str, Any]) -> dict[str, Any]:
        async with limit:
            return await item_quote(core, ctx, item["brief"], profile)

    quotes = await asyncio.gather(*(one(i) for i in items))
    summary = await deps.runs.ledger.summary(ctx, limit=1)
    available = max(0, int(summary.get("available", 0)))
    remaining = available
    out_items: list[dict[str, Any]] = []
    covered_count = 0
    versions: set[str] = set()
    engines: set[str] = set()
    key_parts: list[str] = []
    for item, q in zip(items, quotes, strict=True):
        if "unavailableReason" in q:
            out_items.append(
                {
                    "itemId": item["itemId"],
                    "maxCredits": 0,
                    "typicalIdr": 0,
                    "typicalUsd": 0.0,
                    "covered": False,
                    "unavailableReason": q["unavailableReason"],
                }
            )
            key_parts.append(f"{item['itemId']}:unavailable:{q['unavailableReason']}")
            continue
        # Coverage is a prefix in dispatch order: once an item is not covered, later ones wait.
        pending = item.get("state") in PRICED_STATES
        covered = (
            pending
            and remaining >= q["maxCredits"]
            and all(
                o["covered"]
                for o, i in zip(out_items, items, strict=False)
                if i.get("state") in PRICED_STATES
            )
        )
        if covered:
            remaining -= q["maxCredits"]
            covered_count += 1
        out_items.append(
            {
                "itemId": item["itemId"],
                "maxCredits": q["maxCredits"],
                "typicalIdr": q["typicalIdr"],
                "typicalUsd": q["typicalUsd"],
                "covered": covered,
            }
        )
        if q.get("priceTableVersion"):
            versions.add(q["priceTableVersion"])
        if q.get("engine"):
            engines.add(q["engine"])
        key_parts.append(
            f"{item['itemId']}:{brief_hash(item['brief'])}:{q.get('engine')}:"
            f"{q.get('priceTableVersion')}:{q['maxCredits']}"
        )
    priced = [
        (o, q)
        for o, q, i in zip(out_items, quotes, items, strict=True)
        if "unavailableReason" not in q and i.get("state") in PRICED_STATES
    ]
    pending_items = [
        o for o, i in zip(out_items, items, strict=True) if i.get("state") in PRICED_STATES
    ]
    key = hashlib.sha256("|".join(sorted(key_parts)).encode()).hexdigest()[:32]
    minutes = core.config.schedule.typical_item_minutes * sum(
        1 for i in items if i.get("state") in PRICED_STATES
    )
    return {
        "estimateKey": key,
        "maxCredits": sum(o["maxCredits"] for o, _ in priced),
        "typicalIdr": sum(o["typicalIdr"] for o, _ in priced),
        "typicalUsd": round(sum(o["typicalUsd"] for o, _ in priced), 4),
        "perkiraan": any(q.get("perkiraan") for _, q in priced),
        "availableCredits": available,
        "coveredCount": covered_count,
        "itemCount": len(pending_items),
        "firstItemCredits": pending_items[0]["maxCredits"] if pending_items else 0,
        "expectedMinutes": minutes,
        **({"priceTableVersion": sorted(versions)[0][:40]} if versions else {}),
        **({"engineServed": ",".join(sorted(engines))[:60]} if engines else {}),
        "items": out_items,
        "computedAt": iso(),
    }


def item_estimate(estimate: dict[str, Any], item_id: str) -> dict[str, Any] | None:
    for entry in estimate.get("items", []):
        if entry["itemId"] == item_id and "unavailableReason" not in entry:
            return {
                "maxCredits": entry["maxCredits"],
                "typicalIdr": entry["typicalIdr"],
                "typicalUsd": entry["typicalUsd"],
                "perkiraan": bool(estimate.get("perkiraan")),
            }
    return None
