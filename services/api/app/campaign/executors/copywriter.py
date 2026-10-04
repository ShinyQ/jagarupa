"""Copywriter executor (T037, T067, FR-052 to FR-055).

Bahasa Indonesia first, natively, in the brand register preset (sapaan, emoji budget), fact-first
with at least 2 brief facts; prices, promo values, periods and registration numbers only as typed
placeholders filled later from data. Code checks (`copy_checks.check_copy`: banned phrases from the
rules hook or seed plus brand terms, no em or en dash as a dash, exclamation, word and emoji
limits, facts present, sapaan) trigger one rewrite, then the copy is flagged. English, when asked,
is derived from the final Bahasa. Disclaimers come from `RulesHook.copy_checks` as exact strings in
a separate field; copy findings are emitted with stage `copy`. A failure after a composited
candidate exists leaves the run `partial` (missing `copy`).
"""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from typing import Any

from agent_framework import Executor, WorkflowContext, handler

from app.campaign import hooks
from app.campaign.agents import AgentFailed, text_part
from app.campaign.copy_checks import check_copy
from app.campaign.events import CampaignEmitter, ProgressEvent
from app.campaign.executors.common import call_agent, guard, json_part, out, step
from app.campaign.executors.state import CampaignState, CopyDone, RefsDone, Verdict
from app.campaign.hooks.base import CopyRules
from app.campaign.models import CopyChecks, CopyPack, CopyVariant, Disclaimer, new_id
from app.channels.catalog import catalog
from app.channels.checks._base import term_pattern
from app.channels.checks.content import own_platform_names

SYSTEM_ID = (
    "You are the Copywriter of JagaRupa for Indonesian small sellers. Write natively in Bahasa "
    "Indonesia in the given register and sapaan, casual and honest, fact-first: use at least two "
    "of the given facts word for word. Output a headline, a caption, a call to action and 0 to 5 "
    "hashtags. Never write prices, discounts, dates or registration numbers as numbers: use only "
    "the allowed placeholder tokens, for example {harga_promo}. No em dashes or en dashes, at most "
    "one exclamation mark, stay within the word and emoji limits, avoid cliches and the banned "
    "phrases. Never invent claims. The headline and call to action are printed on the image: "
    "never name the platforms in imageForbiddenNames there (say toko kami or tanya kami instead); "
    "the caption may name them. Return JSON only."
)
SYSTEM_EN = (
    "Translate this Bahasa Indonesia campaign copy into natural English for the same seller. "
    "Keep facts, placeholder tokens and hashtags as they are, keep the tone casual, no em dashes, "
    "at most one exclamation mark. Return JSON only."
)
REWRITE = "Rewrite to fix these problems: {problems}. Keep the facts. Return JSON only."
PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")
LITERAL_PRICE = re.compile(r"\bRp\.?\s?\d|\b\d{1,3}([.,]\d{3})+\b|\b\d+\s?%")


def allowed_placeholders(state: CampaignState) -> set[str]:
    brief = state.brief
    allowed: set[str] = set()
    promo = brief.promo
    if brief.priceIdr is not None or (promo and promo.normalPriceIdr is not None):
        allowed.add("harga")
    if promo and promo.promoPriceIdr is not None:
        allowed.add("harga_promo")
    if promo and promo.percent is not None:
        allowed.add("diskon")
    if promo and promo.startDate and promo.endDate:
        allowed.add("periode")
    if brief.showRegistration != "none":
        allowed.add("no_registrasi")
    return allowed


def image_forbidden_names(channels: list[str]) -> list[str]:
    """Platform names the composer would print on a channel that CH-012 blocks there.

    Headline and CTA are shared by every selected channel, so a name is forbidden as soon as one
    selected channel does not own it (Shopee is fine on shopee_main, not on wa_status_9x16)."""
    cat = catalog()
    check = cat.checks.get("CH-012")
    if check is None:
        return []
    lexicon = [str(t) for t in check.params.get("lexicon") or []]
    forbidden: set[str] = set()
    for channel_id in channels:
        pack = cat.packs.get(channel_id)
        if pack is not None:
            forbidden.update(set(lexicon) - own_platform_names(pack.platform, lexicon))
    return [t for t in lexicon if t in forbidden]


def variant_problems(
    state: CampaignState, variant: CopyVariant, rules: CopyRules, lang: str
) -> tuple[list[str], dict[str, Any]]:
    brand = state.brand
    assert brand is not None
    data = variant.model_dump()
    result = check_copy(
        data,
        facts=list(state.brief.facts or []),
        banned=rules.banned.get(lang, []),
        brand_banned=list(brand.banned_terms),
        limits=dict(state.profile.copy_limits),
        emoji_budget=brand.emoji_budget,
        sapaan=brand.sapaan,
        lang=lang,
    )
    problems = list(result.violations)
    text = " ".join([variant.headline, variant.caption, variant.cta])
    allowed = allowed_placeholders(state)
    used = set(PLACEHOLDER.findall(text))
    problems.extend(f"placeholder_not_allowed:{p}" for p in sorted(used - allowed))
    if LITERAL_PRICE.search(PLACEHOLDER.sub("", text)):
        problems.append("literal_number_use_placeholder")
    on_image = " ".join([variant.headline, variant.cta])
    problems.extend(
        f"platform_name_on_image:{name}"
        for name in image_forbidden_names(list(state.brief.channels))
        if term_pattern(name).search(on_image)
    )
    return problems, result.as_doc()


def clean_variant(state: CampaignState, variant: CopyVariant) -> CopyVariant:
    text = " ".join([variant.headline, variant.caption, variant.cta])
    used = [p for p in dict.fromkeys(PLACEHOLDER.findall(text)) if p in allowed_placeholders(state)]
    return variant.model_copy(update={"placeholders": used, "hashtags": variant.hashtags[:5]})


def payload(state: CampaignState, rules: CopyRules) -> dict[str, Any]:
    brand = state.brand
    sb = state.structured_brief
    assert brand is not None
    return {
        "task": "copy_id",
        "register": brand.register,
        "sapaan": brand.sapaan,
        "emojiBudget": brand.emoji_budget,
        "limits": dict(state.profile.copy_limits),
        "facts": list(state.brief.facts or []),
        "keyMessage": sb.keyMessage if sb else state.brief.keyMessage,
        "objective": sb.objective if sb else None,
        "occasion": state.brief.occasion,
        "promoType": state.brief.promo.type if state.brief.promo else None,
        "channels": list(state.brief.channels),
        "allowedPlaceholders": sorted(allowed_placeholders(state)),
        "imageForbiddenNames": image_forbidden_names(list(state.brief.channels)),
        "bannedPhrases": rules.banned.get("id", [])[:80],
    }


RuleCheck = Callable[[CopyVariant, str], Awaitable[tuple[list[dict[str, Any]], list[dict]]]]


def rule_fixes(rules: CopyRules) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """(pack fix hints, cited playbook passages) for the copywriter-targeted findings of a
    draft (008 `rule_findings`; empty for the 006 default hook)."""
    fixes: list[dict[str, Any]] = []
    passages: list[dict[str, Any]] = []
    for f in rules.rule_findings:
        if f.get("severity") == "INFO" or f.get("target") != "copywriter":
            continue
        fixes.append(
            {
                "ruleId": f["ruleId"],
                "quote": (f.get("evidence") or {}).get("quote"),
                "fixHint": f.get("fixHint"),
                "suggestion": f.get("suggestion"),
            }
        )
        for c in f.get("playbookCitations") or []:
            passages.append(
                {"ruleId": f["ruleId"], "section": c.get("section"), "text": c.get("excerpt")}
            )
    return fixes[:10], passages[:6]


def draft_checker(state: CampaignState, rules_hook: Any) -> RuleCheck:
    async def check(variant: CopyVariant, lang: str) -> tuple[list[dict[str, Any]], list[dict]]:
        draft = CopyPack(id=new_id("copy"), runId=state.run_id, languages={lang: variant})
        return rule_fixes(await rules_hook.copy_checks(state.ctx, draft, state.brief, state.brand))

    return check


def passages_part(passages: list[dict[str, Any]]) -> dict[str, Any]:
    """UMKM playbook passages as delimited reference documents (G3 style, already screened)."""
    from app.guardrails.tool_output import delimit

    docs = [
        {"source": f"playbook:{p['ruleId']}", "text": str(p.get("text") or "")[:300]}
        for p in passages
        if p.get("text")
    ]
    return text_part(delimit(docs))


async def write(
    state: CampaignState,
    system: str,
    content: list[dict[str, Any]],
    rules: CopyRules,
    lang: str,
    rule_check: RuleCheck | None = None,
) -> tuple[CopyVariant, list[str], dict[str, Any], int]:
    result = await call_agent(state, "copywriter", system, content, CopyVariant)
    variant = result.data
    problems, checks = variant_problems(state, variant, rules, lang)
    fixes, passages = await rule_check(variant, lang) if rule_check else ([], [])
    problems.extend(f"rule:{f['ruleId']}" for f in fixes if f"rule:{f['ruleId']}" not in problems)
    rewrites = 0
    # FR-058: the violations of the first draft are kept for the audit record (check codes and
    # catalog phrases only, never the copy text).
    state.copy_first_violations[lang] = list(problems)
    if problems:
        rewrites = 1
        retry = [
            *content,
            json_part({"previousCopy": variant.model_dump()}),
            json_part({"instruction": REWRITE.format(problems=", ".join(problems[:20]))}),
        ]
        if fixes:
            # 008: pack fix hints, and cited playbook passages as delimited documents.
            retry.append(json_part({"ruleFixes": fixes}))
        if passages:
            retry.append(passages_part(passages))
        result = await call_agent(state, "copywriter", system, retry, CopyVariant)
        variant = result.data
        problems, checks = variant_problems(state, variant, rules, lang)
    return clean_variant(state, variant), problems, checks, rewrites


async def run_copy(state: CampaignState, wctx: WorkflowContext) -> None:
    brand = state.brand
    assert brand is not None
    await out(wctx, state, CampaignEmitter.progress_event("copy"))
    await step(wctx, state, "copywriter", "started")
    rules_hook = hooks.get("rules")
    rules = await rules_hook.copy_checks(state.ctx, None, state.brief, brand)
    try:
        id_variant, problems, checks, rewrites = await write(
            state,
            SYSTEM_ID,
            [json_part(payload(state, rules))],
            rules,
            "id",
            draft_checker(state, rules_hook) if rules.rules_fingerprint else None,
        )
        languages = {"id": id_variant}
        flags = list(problems)
        if "en" in state.brief.languages:
            en_variant, en_problems, _, _ = await write(
                state,
                SYSTEM_EN,
                [json_part({"task": "copy_en", "copy": id_variant.model_dump()})],
                rules,
                "en",
            )
            languages["en"] = en_variant
            flags.extend(f"en:{p}" for p in en_problems)
    except AgentFailed:
        state.missing.append("copy")
        await step(wctx, state, "copywriter", "failed", reason_code="agent_failed")
        return
    copy_id = new_id("copy")
    pack = CopyPack(
        id=copy_id,
        runId=state.run_id,
        candidateId=state.chosen_id,
        languages=languages,
        register=brand.register,
        checks=CopyChecks.model_validate(checks),
        rewrites=rewrites,
        flags=flags,
    )
    final_rules = await rules_hook.copy_checks(state.ctx, pack, state.brief, brand)
    pack.disclaimers = [Disclaimer.model_validate(d) for d in final_rules.disclaimers]
    # 008: composition directives (halal_mark, registration_text, ai_label) for the Composer.
    pack.directives = [dict(d) for d in final_rules.directives]
    pack.findings = list(final_rules.findings)
    pack.ruleFindings = [dict(f) for f in final_rules.rule_findings]
    if pack.findings:
        pack.flags.extend(f"finding:{f.ruleId}" for f in pack.findings)
    playbook = final_rules.playbook or {}
    if final_rules.rules_fingerprint:
        # 008 audit record (FR-068): playbook version and status of the copy stage.
        state.campaign.setdefault("rules", {})["playbook"] = {
            k: playbook[k] for k in ("status", "playbookVersion") if playbook.get(k)
        }
    doc = pack.model_dump(mode="json", by_alias=True, exclude_none=True)
    await state.deps.repo.put_doc(state.ctx, doc)
    state.copy = pack
    for finding in pack.findings:
        if state.chosen_id:
            await out(
                wctx, state, CampaignEmitter.finding_event(state.chosen_id, "copy", 0, finding)
            )
    await out(
        wctx,
        state,
        CampaignEmitter.copy_ready_event(
            copy_id,
            list(languages),
            brand.register,
            bool(pack.flags),
            rewrites=rewrites,
            disclaimers=len(pack.disclaimers),
        ),
    )
    params: dict[str, Any] = {"rewrites": rewrites}
    if playbook.get("status") == "degraded":
        params["playbook"] = "degraded"  # timeline notice: guidance unavailable, rules enforced
    await step(wctx, state, "copywriter", "completed", params=params)


class CopywriterExecutor(Executor):
    def __init__(self, state: CampaignState) -> None:
        super().__init__(id="copywriter")
        self.state = state

    async def _run(self, ctx: WorkflowContext) -> None:
        state = self.state
        await guard(state, "copywriter", run_copy(state, ctx))
        if state.failure is not None and state.composited():
            # FR-065: a later-step failure after a composited candidate ends `partial`.
            state.failure = None
            if "copy" not in state.missing:
                state.missing.append("copy")
        if not state.stopped():
            await ctx.send_message(CopyDone(copy_id=state.copy.id if state.copy else None))

    @handler
    async def after_guardian(
        self, msg: Verdict, ctx: WorkflowContext[CopyDone, ProgressEvent]
    ) -> None:
        await self._run(ctx)

    @handler
    async def without_images(
        self, msg: RefsDone, ctx: WorkflowContext[CopyDone, ProgressEvent]
    ) -> None:
        await self._run(ctx)
