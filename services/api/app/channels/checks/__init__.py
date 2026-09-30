"""Channel check evaluators CH-001 to CH-027 (FR-042, FR-043, research R15).

`evaluate` runs every catalog check for one pack and one `CheckSubject`: activation from the pack
fields, code part first, then the vision part as a `delegated` result carrying the catalog
instruction for the 007 vision judge. Vision never overrides a code fail (constitution V): a
`code_vision` check is delegated only when its code part passed.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from typing import TYPE_CHECKING, Any

from app.channels.checks import (
    background,
    content,
    crops,
    file,
    geometry,
    lineage,
    listing,
    overlays,
    provenance,
)
from app.channels.checks._base import Env, Outcome, clamp_box, not_applicable
from app.channels.checks.subject import CheckSubject, OcrLine
from app.channels.models import CheckResult

if TYPE_CHECKING:
    from app.channels.catalog import Catalog
    from app.channels.models import ChannelPack, CheckDef

logger = logging.getLogger(__name__)

EVALUATORS: dict[str, Callable[[Env], Outcome]] = {
    **geometry.EVALUATORS,
    **file.EVALUATORS,
    **overlays.EVALUATORS,
    **background.EVALUATORS,
    **content.EVALUATORS,
    **provenance.EVALUATORS,
    **lineage.EVALUATORS,
    **crops.EVALUATORS,
    **listing.EVALUATORS,
}

__all__ = ["EVALUATORS", "CheckSubject", "OcrLine", "envelope", "evaluate", "evaluate_one"]


def is_active(check: CheckDef, pack: ChannelPack, subject: CheckSubject) -> bool:
    if check.activation.kind == "listing":
        return subject.listing_count is not None or bool(subject.listing_hashes)
    return check.active_for(pack)


def evaluate(
    catalog: Catalog,
    pack: ChannelPack,
    subject: CheckSubject,
    *,
    only_code: bool = False,
    rule_ids: Iterable[str] | None = None,
) -> list[CheckResult]:
    """All catalog checks for `pack`, ordered by rule id.

    `only_code=True` is the Composer pre-flight: vision-only checks are skipped and `code_vision`
    checks report their code part only (never `delegated`). `rule_ids` limits the run."""
    wanted = set(rule_ids) if rule_ids else None
    results = []
    for rule_id in sorted(catalog.checks):
        check = catalog.checks[rule_id]
        if wanted is not None and rule_id not in wanted:
            continue
        if only_code and check.method == "vision":
            continue
        results.append(evaluate_one(Env(catalog, pack, check, subject), only_code=only_code))
    return results


def evaluate_one(env: Env, *, only_code: bool = False) -> CheckResult:
    check = env.check
    if not is_active(check, env.pack, env.subject):
        return to_result(env, not_applicable())
    if check.method == "vision":
        return to_result(env, Outcome("delegated", reason="vision_delegated"))
    fn = EVALUATORS.get(check.ruleId)
    if fn is None:
        outcome = Outcome("not_evaluated", reason="input_missing")
    else:
        try:
            outcome = fn(env)
        except Exception as exc:  # noqa: BLE001 - one broken input never hides the other checks
            logger.warning("channel check %s failed: %s", check.ruleId, type(exc).__name__)
            outcome = Outcome("not_evaluated", reason="input_missing")
    if check.method == "code_vision" and not only_code and outcome.status == "pass":
        outcome = Outcome(
            "delegated",
            reason="vision_delegated",
            expected=outcome.expected,
            actual=outcome.actual,
            params=outcome.params,
        )
    return to_result(env, outcome)


def to_result(env: Env, outcome: Outcome) -> CheckResult:
    check, pack = env.check, env.pack
    status = outcome.status
    body: dict[str, Any] = {
        "ruleId": check.ruleId,
        "status": status,
        "severity": check.severity_for(pack),
        "method": check.method,
        "reason": outcome.reason,
        "fix": check.fix,
        "targetAgent": check.target,
        "messageKey": check.sellerKey if status == "fail" else f"channels.check.status.{status}",
        "params": dict(list((outcome.params or {}).items())[:8]) or None,
        "expected": outcome.expected[:120] if outcome.expected else None,
        "actual": outcome.actual[:120] if outcome.actual else None,
        "region": clamp_box(outcome.region) if outcome.region else None,
        "verified": bool(pack.verified and check.verified),
        "mapsTo": list(check.mapsTo)[:6] or None,
    }
    if status == "delegated" and check.visionInstruction:
        body["visionInstruction"] = " ".join(check.visionInstruction.split())[:600]
    return CheckResult.model_validate(body)


def envelope(catalog: Catalog, pack: ChannelPack, results: list[CheckResult]) -> dict[str, Any]:
    """`channel-check.v1` document for one pack."""
    return {
        "schemaVersion": 1,
        "channelId": pack.channelId,
        "catalogVersion": catalog.version,
        "groupVersion": catalog.groups[pack.group].version,
        "results": [r.dump() for r in results[:40]],
    }
