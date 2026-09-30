"""Transcript screening (T041, FR-017 to FR-021, research R6).

The G1 input gate (Prompt Shields, text moderation, blocklists `jr-id-terms` and
`jr-brand-banned`, real-person names) and the deterministic claims scan (`RulesHook.scan_text`)
run in parallel on the masked transcript before any language model sees it.

Reclassification (FR-019): a blocklist block whose matched terms are all claims lexicon findings is
a claim to fix, not a refusal. The gate is re-run on the text with those claim spans masked; if that
passes, the screening allows and the findings flag the claim. Prompt attacks, harm, other blocklist
terms and names always block. Any gate error or timeout fails closed (`G1_UNAVAILABLE`); a rules
scan error is `RULES_UNAVAILABLE` (also no mapping).
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from typing import TYPE_CHECKING, Any

from app.core.ids import iso
from app.guardrails.input_gate import GateDecision, GateInput, run_gate

if TYPE_CHECKING:
    from app.campaign.hooks.base import BrandContext, ScanResult
    from app.guardrails.input_gate import InputGate
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

RUN_KIND = "voice_brief"
FIELD = "transcript"


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]


def rules_scanner() -> Any:
    """The registered rules hook when it offers `scan_text` (008), else the 006 default."""
    from app.campaign import hooks
    from app.campaign.hooks.rules import DefaultRules

    try:
        hook = hooks.get("rules")
    except LookupError:
        hook = None
    if hook is not None and callable(getattr(hook, "scan_text", None)):
        return hook
    return DefaultRules()


def mask_spans(text: str, findings: list[dict[str, Any]]) -> str:
    chars = list(text)
    for finding in findings:
        ev = finding.get("evidence") or {}
        for i in range(int(ev.get("start", 0)), min(len(chars), int(ev.get("end", 0)))):
            if not chars[i].isspace():
                chars[i] = "*"
    return "".join(chars)


def _hits_are_claims(decision: GateDecision, findings: list[dict[str, Any]]) -> bool:
    """False when a reported blocklist item is clearly not one of the claim findings."""
    if not decision.blocklist_hits:
        return True
    quotes = [str((f.get("evidence") or {}).get("quote", "")).lower() for f in findings]
    for hit in decision.blocklist_hits:
        term = hit.term.lower().strip()
        if term and not any(term in q or q in term for q in quotes if q):
            return False
    return True


class TranscriptScreening:
    def __init__(self, gate: InputGate, timeout_seconds: float) -> None:
        self.gate = gate
        self.timeout = timeout_seconds

    def _input(self, ctx: TenantContext, text: str, locale: str) -> GateInput:
        return GateInput(
            tenant_id=ctx.tenant_id,
            user_id=ctx.user_id,
            run_kind=RUN_KIND,
            text_fields={FIELD: text},
            locale=locale,
        )

    async def _scan(
        self, ctx: TenantContext, text: str, brand: BrandContext | None, category: str | None
    ) -> ScanResult | None:
        try:
            return await rules_scanner().scan_text(ctx, text, brand, category)
        except Exception as exc:  # noqa: BLE001 - fail closed: no mapping without the scan
            logger.warning("voice rules scan failed: %s", type(exc).__name__)
            return None

    async def screen(
        self,
        ctx: TenantContext,
        text: str,
        brand: BrandContext | None,
        product_category: str | None = None,
        locale: str = "id",
    ) -> dict[str, Any]:
        decision, scan = await asyncio.gather(
            run_gate(self.gate, self._input(ctx, text, locale), self.timeout),
            self._scan(ctx, text, brand, product_category),
        )
        findings = list(scan.findings) if scan else []
        record: dict[str, Any] = {
            "at": iso(),
            "textHash": text_hash(text),
            "decision": "allow",
            "reasonCode": "",
            "gateVersion": decision.gate_version,
            "findings": findings,
            "packVersions": list(scan.pack_versions) if scan else [],
            "rulesFingerprint": scan.fingerprint if scan else "",
        }
        if decision.error:
            record.update(decision="unavailable", reasonCode="G1_UNAVAILABLE", findings=[])
            return record
        if not decision.allow:
            if (
                decision.reason_code.startswith("blocklist_")
                and findings
                and _hits_are_claims(decision, findings)
            ):
                second = await run_gate(
                    self.gate, self._input(ctx, mask_spans(text, findings), locale), self.timeout
                )
                if second.error:
                    record.update(decision="unavailable", reasonCode="G1_UNAVAILABLE", findings=[])
                    return record
                if second.allow:
                    record["reclassified"] = True
                else:
                    record.update(decision="block", reasonCode=second.reason_code)
                    return record
            else:
                record.update(decision="block", reasonCode=decision.reason_code)
                return record
        if scan is None:
            record.update(decision="unavailable", reasonCode="RULES_UNAVAILABLE")
        return record
