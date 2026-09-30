"""`RulesHookImpl` (T019): the 008 implementation of the 006 `RulesHook` protocol, registered at
api startup with `hooks.register("rules", impl)` (replacing the 006 default).

- `resolve` selects and merges packs from the `PackStore` (cached per tenant, brand, category,
  channels, references, banned terms, date and `publishSeq`); a store that failed to load raises
  `RULES_UNAVAILABLE` so pre-check and admission fail closed.
- `precheck` (006 signature) is deterministic only and returns rule-finding.v1 items as
  `PrecheckFinding`.
- `copy_checks` (006 signature) and `text_checks` return `CopyRules` carrying copy-rules.v1; the
  run's pinned rule set (`BrandContext.rules`, set at the brand-context step) is reused so later
  publishes never affect a running run (FR-014). Findings get cited playbook guidance when a
  `PlaybookRetriever` is wired (advisory only; degraded guidance never blocks).
- `copy_checks` runs the LLM pass (`RulesJudge`, T041) after the deterministic phase unless a
  deterministic BLOCKER exists; without a judge or on failure LLM rules stay `not_evaluated`
  with INFO `RUL-LLM-01`.

How the 007 Guardian rules bridge calls this hook (007 owns that code):
- OCR text of a candidate (`in_loop`) or of every composed asset (`final`):
  `await hooks.get("rules").text_checks(ctx, {"ocr": text} or {"ocr.<channel>": text, ...},
  brief, brand, stage)`; map `CopyRules.rule_results` (per rule id: pass, fail, not_applicable,
  not_evaluated, delegated) onto `rules_hook` gates and `CopyRules.rule_findings`
  (rule-finding.v1) onto verdict findings (`fix: input` and `target: user` map to `none`); keep
  the full findings in `guardian_verdict.rulesFindings[]`. At `final` the required disclaimers
  and the registration text are verified in the OCR text (ocrProfile).
- `await vision_rules(ctx, brand, brief, stage)` adds pack vision instructions (ids,
  severities, reference assets) to the first-pass and final-judge prompts.
- `brand` is the run's `BrandContext`; its pinned `rules` keeps the run on its snapshot.
"""

from __future__ import annotations

import logging
from collections import OrderedDict
from datetime import date
from typing import TYPE_CHECKING, Any

from app.campaign.hooks.base import CopyRules, ScanResult
from app.rules.engine import StageResult, copy_texts, evaluate_stage
from app.rules.findings import OTHER_REASON, to_precheck, to_verdict_finding
from app.rules.resolve import ResolvedRuleSet, ResolveInput, resolve_rule_set, today_jakarta
from app.rules.selection import Selection, load_selection
from app.rules.telemetry import record_findings, rules_span, set_attrs

if TYPE_CHECKING:
    from app.campaign.hooks.base import BrandContext
    from app.campaign.models import PrecheckFinding
    from app.rules.store import PackStore
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

CACHE_SIZE = 256


def llm_facts(brief: Any) -> dict[str, Any]:
    """Typed brief values for the LLM pass (the copy itself travels as delimited data)."""
    data = brief.model_dump(mode="json", exclude_none=True) if hasattr(brief, "model_dump") else {}
    keys = ("goal", "occasion", "promo", "priceIdr", "facts", "claims", "keyMessage")
    return {k: data[k] for k in keys if data.get(k) not in (None, [], "")}


def _channels(brief: Any) -> list[str]:
    if brief is None:
        return []
    channels = getattr(brief, "channels", None)
    if channels is None and isinstance(brief, dict):
        channels = brief.get("channels")
    return list(channels or [])


class RulesHookImpl:
    def __init__(
        self,
        store: PackStore,
        selection: Selection | None = None,
        playbook: Any = None,
        *,
        judge: Any = None,
        today: Any = today_jakarta,
        seed_banned: Any = None,
    ) -> None:
        self.store = store
        self.selection = selection or load_selection()
        self.playbook = playbook
        self.judge = judge
        self.today = today
        self._seed_banned = seed_banned
        self._cache: OrderedDict[str, ResolvedRuleSet] = OrderedDict()

    # Resolution ---------------------------------------------------------------------------------

    async def resolve(
        self,
        ctx: TenantContext,
        brand: BrandContext | None,
        brief: Any,
        at: date | None = None,
        *,
        category: str | None = None,
    ) -> ResolvedRuleSet:
        await self.store.ensure_loaded()
        spec = ResolveInput(
            tenant_id=ctx.tenant_id,
            brand_id=brand.brand_id if brand is not None else None,
            category=(brand.category if brand is not None else None) or category,
            channels=_channels(brief),
            brand_refs=list(brand.rules_packs) if brand is not None else [],
            banned_groups=dict(brand.banned_groups) if brand is not None else {},
            at=at or self.today(),
        )
        key = spec.cache_key(self.store.publish_seq)
        cached = self._cache.get(key)
        if cached is not None:
            self._cache.move_to_end(key)
            return cached
        with rules_span("resolve", ctx) as span:
            rules = resolve_rule_set(self.store, self.selection, spec)
            set_attrs(
                span,
                jagarupa__rules__fingerprint=rules.fingerprint,
                jagarupa__rules__pack_count=len(rules.pack_versions),
                jagarupa__rules__rule_count=len(rules.active_rules),
                jagarupa__rules__unresolved=len(rules.unresolved),
            )
        self._cache[key] = rules
        while len(self._cache) > CACHE_SIZE:
            self._cache.popitem(last=False)
        return rules

    async def _rules_for(
        self, ctx: TenantContext, brand: BrandContext | None, brief: Any
    ) -> ResolvedRuleSet:
        pinned = getattr(brand, "rules", None) if brand is not None else None
        if isinstance(pinned, ResolvedRuleSet):
            return pinned
        return await self.resolve(ctx, brand, brief)

    # 006 methods --------------------------------------------------------------------------------

    async def precheck(
        self, ctx: TenantContext, brief: Any, brand: BrandContext | None
    ) -> list[PrecheckFinding]:
        rules = await self.resolve(ctx, brand, brief)
        with rules_span("precheck", ctx, jagarupa__rules__stage="precheck") as span:
            result = evaluate_stage(
                rules, "precheck", brief=brief, brand=brand, at=rules.evaluation_date
            )
            set_attrs(span, jagarupa__rules__fingerprint=rules.fingerprint)
            record_findings(span, result.findings)
        return [to_precheck(f, self._text_reasons(rules, f)) for f in result.findings]

    async def copy_checks(
        self, ctx: TenantContext, copy: Any, brief: Any, brand: BrandContext
    ) -> CopyRules:
        rules = await self._rules_for(ctx, brand, brief)
        texts = copy_texts(copy) if copy is not None else {}
        with rules_span("copy_checks", ctx, jagarupa__rules__stage="copy") as span:
            result = evaluate_stage(
                rules, "copy", brief=brief, brand=brand, texts=texts, at=self.today()
            )
            set_attrs(
                span,
                jagarupa__rules__fingerprint=rules.fingerprint,
                jagarupa__rules__llm__status=result.llm.get("status"),
            )
            record_findings(span, result.findings if copy is not None else [])
        if copy is not None:
            await self._llm_pass(ctx, result, texts, brief, brand)
        playbook = await self._guidance(ctx, result, "copy") if copy is not None else None
        return self._copy_rules(result, brand, playbook)

    # 008 additive methods -----------------------------------------------------------------------

    async def text_checks(
        self,
        ctx: TenantContext,
        texts: dict[str, str],
        brief: Any,
        brand: BrandContext,
        stage: str,
    ) -> CopyRules:
        rules = await self._rules_for(ctx, brand, brief)
        with rules_span("text_checks", ctx, jagarupa__rules__stage=stage) as span:
            result = evaluate_stage(
                rules, stage, brief=brief, brand=brand, texts=dict(texts), at=self.today()
            )
            set_attrs(span, jagarupa__rules__fingerprint=rules.fingerprint)
            record_findings(span, result.findings)
        playbook = await self._guidance(ctx, result, stage)
        return self._copy_rules(result, brand, playbook)

    async def scan_text(
        self,
        ctx: TenantContext,
        text: str,
        brand: BrandContext | None,
        product_category: str | None,
    ) -> ScanResult:
        """015: the deterministic pre-check evaluators of the resolved packs over free text (the
        voice transcript) as field `transcript`; category from the brand, else the product.
        Raises `RULES_UNAVAILABLE` when packs cannot load (the caller fails closed)."""
        rules = await self.resolve(ctx, brand, None, category=product_category)
        with rules_span("scan_text", ctx, jagarupa__rules__stage="precheck") as span:
            result = evaluate_stage(
                rules,
                "precheck",
                brief={},
                brand=brand,
                texts={"transcript": text},
                at=rules.evaluation_date,
            )
            findings = [
                {**f, "target": "user", "detector": "deterministic"}
                for f in result.findings
                if f.get("field") == "transcript"
                and f.get("detector") == "deterministic"
                and "start" in (f.get("evidence") or {})
            ]
            set_attrs(span, jagarupa__rules__fingerprint=rules.fingerprint)
            record_findings(span, findings)
        return ScanResult(
            findings=findings, pack_versions=rules.pack_versions, fingerprint=rules.fingerprint
        )

    async def vision_rules(
        self, ctx: TenantContext, brand: BrandContext, brief: Any, stage: str
    ) -> list[dict[str, Any]]:
        rules = await self._rules_for(ctx, brand, brief)
        return evaluate_stage(rules, stage, brief=brief, brand=brand, texts={}).vision_rules

    async def generation_constraints(
        self, ctx: TenantContext, brand: BrandContext, brief: Any
    ) -> list[dict[str, Any]]:
        rules = await self._rules_for(ctx, brand, brief)
        return evaluate_stage(
            rules, "copy", brief=brief, brand=brand, texts={}
        ).generation_constraints

    async def channel_checks(
        self,
        ctx: TenantContext,
        composed: dict[str, Any],
        brand: BrandContext | None,
        ocr: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        """Channel checks through the 009 channel pack provider (`channel-check.v1` results).
        Without a provider, CH ids mapped by pack rules stay `not_evaluated` (never a pass)."""
        from app.campaign.hooks.channel_provider import get_channel_pack_provider

        provider = get_channel_pack_provider()
        if provider is not None:
            return await provider.channel_checks(ctx, composed, brand, ocr=ocr)
        rules = await self._rules_for(ctx, brand, None)
        ch_ids = sorted({m for r in rules.rules for m in r.maps_to if m.startswith("CH-")})
        return [
            {"ruleId": ch, "status": "not_evaluated", "reason": "pack_unresolved"} for ch in ch_ids
        ]

    # Helpers ------------------------------------------------------------------------------------

    async def _llm_pass(
        self,
        ctx: TenantContext,
        result: StageResult,
        texts: dict[str, str],
        brief: Any,
        brand: BrandContext | None,
    ) -> None:
        """T041: judge the copy with the LLM when LLM rules apply and no deterministic BLOCKER
        exists; otherwise the engine's `llm` status and `RUL-LLM-01` notice stand."""
        from app.rules.evaluators.llm_text import apply_judgment

        if self.judge is None or result.llm.get("status") != "unavailable" or not texts:
            return
        outcome = await self.judge.judge(
            ctx,
            result.llm_rules,
            texts,
            llm_facts(brief),
            run_id=getattr(brand, "run_id", None),
        )
        apply_judgment(result, result.llm_rules, outcome, texts)

    @staticmethod
    def _text_reasons(rules: ResolvedRuleSet, finding: dict[str, Any]) -> frozenset[str]:
        ids = finding.get("confirmReasonIds") or []
        return frozenset(
            {OTHER_REASON}
            | {r for r in ids if (rules.confirm_reasons.get(r) or {}).get("requiresText")}
        )

    def banned_phrases(self, result: StageResult, brand: BrandContext | None) -> dict[str, list]:
        if self._seed_banned is not None:
            seed = self._seed_banned
        else:
            from app.campaign.config import banned_phrases_copy

            seed = banned_phrases_copy()
        brand_terms = list(brand.banned_terms) if brand is not None else []
        return {
            lang: list(
                dict.fromkeys(
                    [*seed.get(lang, []), *result.banned_terms.get(lang, []), *brand_terms]
                )
            )
            for lang in ("id", "en")
        }

    async def _guidance(
        self, ctx: TenantContext, result: StageResult, stage: str
    ) -> dict[str, Any] | None:
        """Attach cited playbook guidance to the findings; never changes a finding."""
        if self.playbook is None:
            return {"status": "disabled", "mode": "none", "citationCount": 0}
        findings = [f for f in result.findings if f["severity"] != "INFO"]
        if not findings:
            return {"status": "skipped", "mode": "none", "citationCount": 0}
        try:
            guidance = await self.playbook.guidance_for_findings(ctx, findings, stage)
        except Exception as exc:  # noqa: BLE001 - guidance is advisory; degrade, never block
            logger.warning("playbook guidance failed: %s", type(exc).__name__)
            return {"status": "degraded", "mode": "none", "citationCount": 0}
        count = 0
        for finding in findings:
            cites = [
                c.model_dump(mode="json") if hasattr(c, "model_dump") else dict(c)
                for c in guidance.citations_for(finding["ruleId"])
            ][:3]
            if cites:
                finding["playbookCitations"] = cites
                count += len(cites)
        status: dict[str, Any] = {
            "status": getattr(guidance, "status", "ok"),
            "mode": getattr(guidance, "mode", "minimal"),
            "citationCount": count,
        }
        version = getattr(guidance, "playbookVersion", None)
        if version:
            status["playbookVersion"] = version
        dropped = getattr(guidance, "droppedForSafety", None)
        if dropped:
            status["droppedForSafety"] = int(dropped)
        return status

    def _copy_rules(
        self, result: StageResult, brand: BrandContext | None, playbook: dict[str, Any] | None
    ) -> CopyRules:
        return CopyRules(
            disclaimers=[dict(d) for d in result.required_disclaimers],
            banned=self.banned_phrases(result, brand),
            findings=[to_verdict_finding(f) for f in result.findings if f["severity"] != "INFO"],
            directives=list(result.directives),
            required_disclaimers=list(result.required_disclaimers),
            rule_findings=list(result.findings),
            rule_results=list(result.rule_results),
            vision_rules=list(result.vision_rules),
            generation_constraints=list(result.generation_constraints),
            pack_versions=result.rules.pack_versions,
            rules_fingerprint=result.rules.fingerprint,
            stage=result.stage,
            playbook=playbook,
            document=result.document(playbook),
        )
