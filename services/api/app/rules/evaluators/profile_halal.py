"""Profile halal evaluators (T025, T050, research R14): `profile_halal` (mark and wording require
a valid certificate on the check date, expiring notice) and `profile_halal_mandatory` (mandatory
categories from the 18 Oct 2026 mandate, `tidak_perlu` exemption, notice window through the rule
dates), plus the `halal_mark` directive with the certificate id and `validUntil`.

Certificate status is recomputed from `expiresAt` on the Asia/Jakarta check date, so an expiry
between pre-check and the final gate is seen at the final gate."""

from __future__ import annotations

import re
from datetime import date
from typing import TYPE_CHECKING, Any

from app.rules.evaluators.base import EvalContext, Outcome
from app.rules.findings import make_finding

if TYPE_CHECKING:
    from app.rules.resolve import EffectiveRule

VALID = frozenset({"valid", "expiring"})
DEFAULT_EXPIRING_DAYS = 30
CERT_ID = re.compile(r"^hc-[0-9A-Za-z]{10,40}$")
HALAL_WORD = re.compile(r"(?<!\w)halal(?!\w)", re.IGNORECASE)


def _date(value: Any) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def halal_status_on(
    product: dict[str, Any] | None, at: date, expiring_days: int = DEFAULT_EXPIRING_DAYS
) -> str:
    """`valid`, `expiring` (within `expiring_days`), `expired` or `none` on `at`."""
    halal = (product or {}).get("halal") or {}
    status = halal.get("status") or "none"
    if status == "none":
        return "none"
    expires = _date(halal.get("expiresAt") or halal.get("validUntil"))
    if expires is None:
        return status
    if expires < at:
        return "expired"
    if (expires - at).days <= expiring_days:
        return "expiring"
    return "valid"


def halal_valid_on(product: dict[str, Any] | None, at: date) -> bool:
    return halal_status_on(product, at) in VALID


def halal_directive(rule: EffectiveRule, ctx: EvalContext) -> dict[str, Any] | None:
    """`halal_mark` directive: only when the seller asked for the mark and the certificate is
    valid on the check date (SC-008)."""
    if not ctx.brief.get("showHalalMark") or not halal_valid_on(ctx.product, ctx.at):
        return None
    halal = ctx.product.get("halal") or {}
    directive: dict[str, Any] = {
        "type": "halal_mark",
        "ruleId": rule.id,
        "assetRef": "halal_mark_official",
    }
    if ctx.product.get("skuClusterId"):
        directive["skuClusterId"] = str(ctx.product["skuClusterId"])[:60]
    cert_id = halal.get("certId")
    if cert_id and CERT_ID.match(str(cert_id)):
        directive["certId"] = cert_id
    until = _date(halal.get("expiresAt") or halal.get("validUntil"))
    if until is not None:
        directive["validUntil"] = until.isoformat()
    return directive


def evaluate(rule: EffectiveRule, ctx: EvalContext) -> Outcome:
    check = rule.params.get("check")
    days = int(rule.params.get("expiringDays") or DEFAULT_EXPIRING_DAYS)
    status = halal_status_on(ctx.product, ctx.at, days)
    halal = ctx.product.get("halal") or {}
    until = _date(halal.get("expiresAt"))
    out = Outcome()
    if check == "mark_requires_valid_certificate":
        if ctx.brief.get("showHalalMark"):
            if status not in VALID:
                out.findings.append(
                    make_finding(
                        rule,
                        "showHalalMark",
                        evidence={"expected": "valid", "found": status},
                        params={"status": status},
                    )
                )
            else:
                directive = halal_directive(rule, ctx)
                if directive:
                    out.directives.append(directive)
        return out.settle()
    if check == "wording_requires_valid_certificate":
        if status in VALID:
            return out
        for path, text in ctx.texts.items():
            match = HALAL_WORD.search(text or "")
            if match:
                out.findings.append(
                    make_finding(
                        rule,
                        path,
                        evidence={
                            "quote": match.group(),
                            "start": match.start(),
                            "end": match.end(),
                        },
                        params={"term": match.group(), "status": status},
                    )
                )
        return out.settle()
    if check == "expiring_notice":
        if ctx.brief.get("showHalalMark") and status == "expiring" and until is not None:
            out.findings.append(
                make_finding(
                    rule,
                    "showHalalMark",
                    evidence={"expected": "valid", "found": "expiring"},
                    params={"validUntil": until.isoformat(), "days": (until - ctx.at).days},
                )
            )
        return out.settle()
    return Outcome.na(None)


def evaluate_mandatory(rule: EffectiveRule, ctx: EvalContext) -> Outcome:
    """HAL-05: a product in a mandatory category needs a valid certificate from the rule's
    effective date (INFO notice inside the notice window, handled by the finding builder)."""
    categories = set(rule.params.get("mandatoryCategories") or [])
    if ctx.category not in categories:
        return Outcome.na(None)
    answer = (ctx.profile or {}).get("halalAnswer")
    if answer and answer in set(rule.params.get("exemptAnswers") or []):
        return Outcome(status="pass")
    if not ctx.product:
        return Outcome(status="not_evaluated", reason="missing_input")
    status = halal_status_on(ctx.product, ctx.at)
    if status in VALID:
        return Outcome(status="pass")
    out = Outcome()
    out.findings.append(
        make_finding(
            rule,
            "profile",
            evidence={"expected": "valid", "found": status},
            params={
                "status": status,
                "category": ctx.category or "",
                "effectiveFrom": rule.effective_from.isoformat(),
                "days": max(0, (rule.effective_from - ctx.at).days),
            },
        )
    )
    return out.settle()
