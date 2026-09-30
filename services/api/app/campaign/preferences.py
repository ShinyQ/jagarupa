"""Reason chips and per-brand preset weights (T064, FR-050, FR-051, research R14).

Chips are stored on the candidate documents and, per brand, in the `preset_preference` document
(`jr/brands`, id `pp-<brandId>`) with run, candidate and preset references. Weights follow the
bounded multiplicative rule of `weights.py` (10% floor, default preset always kept) and are updated
with optimistic concurrency. The Brand Kit version is never touched. The Art Director rotation reads
the weights with `weights_for`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.campaign import hooks
from app.campaign.config import chip_effects, reason_chips
from app.campaign.weights import apply_chips, initial_weights
from app.core.errors import JrError
from app.core.ids import iso
from app.db.errors import Conflict, PreconditionFailed

if TYPE_CHECKING:
    from app.campaign.hooks.base import BrandContext
    from app.campaign.repository import CampaignRepository
    from app.tenancy.context import TenantContext

CHIP_LOG_MAX = 200
RETRIES = 5


def chip_ids() -> set[str]:
    return {c["id"] for c in reason_chips()["chips"]}


def _floor() -> float:
    return float(reason_chips().get("floor", 0.10))


def _boost() -> float:
    return float(reason_chips().get("defaultBoost", 1.5))


def _current_weights(
    doc: dict[str, Any] | None, presets: list[str], default: str | None
) -> dict[str, float]:
    """Stored weights restricted to the brand presets; new presets start at the floor."""
    base = initial_weights(
        presets, default or (presets[0] if presets else ""), boost=_boost(), floor=_floor()
    )
    stored = (doc or {}).get("weights") or {}
    if not stored:
        return base
    merged = {p: float(stored.get(p, _floor())) for p in base}
    return apply_chips(merged, [], default or "", floor=_floor())


async def weights_for(
    repo: CampaignRepository, ctx: TenantContext, brand: BrandContext
) -> dict[str, float]:
    """Selection weights per preset of the brand (initial weights when no chip was stored)."""
    doc, _ = await repo.get_preference(ctx, brand.brand_id)
    return _current_weights(doc, brand.preset_ids, brand.default_preset)


async def run_brand(
    repo: CampaignRepository, ctx: TenantContext, run_id: str
) -> tuple[str, list[str], str | None]:
    """(brandId, preset ids, default preset) from the run's brand snapshot, else the active kit."""
    snaps = await repo.list_run_docs(ctx, run_id, "campaign_brand_snapshot")
    if snaps:
        snap = snaps[0]
        presets = [p["presetId"] for p in snap.get("presets") or [] if p.get("presetId")]
        default = next(
            (p["presetId"] for p in snap.get("presets") or [] if p.get("default")),
            presets[0] if presets else None,
        )
        return snap["brandId"], presets, default
    brand = await hooks.get("brand_knowledge").resolve(ctx, None)
    return brand.brand_id, brand.preset_ids, brand.default_preset


def preset_of(candidate: dict[str, Any]) -> str | None:
    spec = candidate.get("shotSpec") or {}
    return spec.get("presetId") or candidate.get("presetId")


async def record_chips(
    repo: CampaignRepository,
    ctx: TenantContext,
    run_id: str,
    chips: list[dict[str, str]],
    candidates: dict[str, dict[str, Any]],
) -> int:
    """Store chips on the candidates of `run_id` and update the brand weights. Chips already on a
    candidate are ignored (idempotent). Returns the number of new chips."""
    known = chip_ids()
    for item in chips:
        if item["candidateId"] not in candidates:
            raise JrError("CANDIDATE_NOT_FOUND")
        if item["chip"] not in known:
            raise JrError("VALIDATION_ERROR", details={"fields": {"chips.chip": "unknown"}})
    added: list[tuple[dict[str, Any], str]] = []
    changed: dict[str, dict[str, Any]] = {}
    for item in chips:
        cand = changed.get(item["candidateId"]) or candidates[item["candidateId"]]
        current = list(cand.get("chips") or [])
        if item["chip"] in current:
            continue
        cand = {**cand, "chips": [*current, item["chip"]]}
        changed[cand["id"]] = cand
        added.append((cand, item["chip"]))
    if not added:
        return 0
    for cand in changed.values():
        # Re-read right before writing and touch only `chips`: the run writes `status` on the same
        # documents concurrently (pick), so a stale whole-document write would undo it.
        fresh = await repo.get_doc(ctx, cand["id"], "campaign_candidate")
        if fresh is None:
            raise JrError("CANDIDATE_NOT_FOUND")
        merged = list(dict.fromkeys([*(fresh.get("chips") or []), *cand["chips"]]))
        await repo.put_doc(ctx, {**fresh, "chips": merged})
    brand_id, presets, default = await run_brand(repo, ctx, run_id)
    pairs = [(preset_of(c), chip) for c, chip in added]
    at = iso()
    for attempt in range(RETRIES):
        doc, etag = await repo.get_preference(ctx, brand_id)
        weights = _current_weights(doc, presets, default)
        new_weights = apply_chips(
            weights,
            [(p, chip) for p, chip in pairs if p],
            default or "",
            floor=_floor(),
            effects=chip_effects(),
        )
        counts: dict[str, dict[str, int]] = {
            k: dict(v) for k, v in ((doc or {}).get("chipCounts") or {}).items()
        }
        log = list((doc or {}).get("chipLog") or [])
        for (cand, chip), (preset, _) in zip(added, pairs, strict=True):
            key = preset or "unknown"
            counts.setdefault(key, {})[chip] = counts.get(key, {}).get(chip, 0) + 1
            log.append(
                {
                    "runId": run_id,
                    "candidateId": cand["id"],
                    "presetId": preset,
                    "chip": chip,
                    "at": at,
                }
            )
        body = {
            "brandId": brand_id,
            "weights": new_weights,
            "floor": _floor(),
            "chipCounts": counts,
            "chipLog": log[-CHIP_LOG_MAX:],
            "updatedAt": at,
        }
        try:
            await repo.put_preference(ctx, body, etag)
            return len(added)
        except (Conflict, PreconditionFailed):
            if attempt == RETRIES - 1:
                raise JrError("INTERNAL_ERROR", "Preference update conflicted.") from None
    return len(added)  # pragma: no cover
