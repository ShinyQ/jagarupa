"""Lexicon evaluator (T023, research R4 and R5): word-boundary term matching on normalized text
with offsets, per-token affix patterns, exception masking, context conditions (`unless`),
replacement suggestions and exact evidence quotes."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import TYPE_CHECKING, Any

from app.rules.evaluators.base import EvalContext, Outcome, field_lang
from app.rules.evaluators.profile_halal import halal_valid_on
from app.rules.findings import make_finding
from app.rules.normalize import Normalized, normalize, normalize_term, tokens

if TYPE_CHECKING:
    from app.rules.resolve import EffectiveRule

FREE_OFFER_PHRASES = (
    "gratis ongkir",
    "gratis ongkos kirim",
    "gratis kirim",
    "free ongkir",
    "free shipping",
    "free delivery",
)


@dataclass(frozen=True)
class CompiledLexicon:
    lexicon_id: str
    lang: str
    profile: str
    terms: re.Pattern[str] | None
    term_lookup: dict[str, str]
    patterns: tuple[re.Pattern[str], ...]
    exceptions: re.Pattern[str] | None


def _alternation(items: list[str]) -> re.Pattern[str] | None:
    items = sorted({i for i in items if i}, key=len, reverse=True)
    if not items:
        return None
    body = "|".join(re.escape(i) for i in items)
    return re.compile(r"(?<!\w)(?:" + body + r")(?!\w)")


@lru_cache(maxsize=512)
def compile_lexicon(
    lexicon_id: str,
    lang: str,
    profile: str,
    terms: tuple[str, ...],
    patterns: tuple[str, ...],
    exceptions: tuple[str, ...],
) -> CompiledLexicon:
    lookup: dict[str, str] = {}
    for term in terms:
        lookup.setdefault(normalize_term(term, profile), term)
    return CompiledLexicon(
        lexicon_id=lexicon_id,
        lang=lang,
        profile=profile,
        terms=_alternation(list(lookup)),
        term_lookup=lookup,
        patterns=tuple(re.compile(p) for p in patterns),
        exceptions=_alternation([normalize_term(e, profile) for e in exceptions]),
    )


def lexicons_for(rule: EffectiveRule, lexicons: dict[str, dict[str, Any]]) -> list[CompiledLexicon]:
    out: list[CompiledLexicon] = []
    removed = set(rule.removed_exceptions)
    first_profile = "basic"
    for i, lid in enumerate(rule.params.get("lexiconIds") or []):
        lx = lexicons.get(lid)
        if lx is None:
            continue
        profile = lx.get("normalization", "basic")
        if i == 0:
            first_profile = profile
        out.append(
            compile_lexicon(
                lid,
                lx.get("lang", "any"),
                profile,
                tuple(lx.get("terms") or []),
                tuple(lx.get("patterns") or []),
                tuple(e for e in lx.get("exceptions") or [] if e not in removed),
            )
        )
    if rule.extra_terms:
        out.append(
            compile_lexicon(
                f"{rule.id}.extension", "any", first_profile, tuple(rule.extra_terms), (), ()
            )
        )
    return out


@dataclass(frozen=True)
class Match:
    term: str
    start: int
    end: int
    norm_start: int


def find_matches(text: str, lex: CompiledLexicon) -> list[Match]:
    norm: Normalized = normalize(text, lex.profile)
    masked: list[tuple[int, int]] = []
    if lex.exceptions is not None:
        masked = [(m.start(), m.end()) for m in lex.exceptions.finditer(norm.text)]

    def hidden(start: int, end: int) -> bool:
        return any(start < e and s < end for s, e in masked)

    found: list[Match] = []
    if lex.terms is not None:
        for m in lex.terms.finditer(norm.text):
            if hidden(m.start(), m.end()):
                continue
            o_start, o_end = norm.original_span(m.start(), m.end())
            found.append(
                Match(lex.term_lookup.get(m.group(), m.group()), o_start, o_end, m.start())
            )
    if lex.patterns:
        for token, start, end in tokens(norm):
            if hidden(start, end) or any(f.norm_start == start for f in found):
                continue
            if any(p.search(token) for p in lex.patterns):
                o_start, o_end = norm.original_span(start, end)
                found.append(Match(token, o_start, o_end, start))
    return found


def longest(matches: list[Match]) -> list[Match]:
    """Overlapping matches (across lexicons of the rule, for example `cure_core` inside
    `food_health_claims`) keep only the longest span, so one phrase is one finding."""
    kept: list[Match] = []
    for m in sorted(matches, key=lambda m: (-(m.end - m.start), m.start)):
        if not any(m.start < k.end and k.start < m.end for k in kept):
            kept.append(m)
    return sorted(kept, key=lambda m: m.start)


def _free_offer(ctx: EvalContext, text: str, match: Match) -> bool:
    promo_type = ctx.promo.get("type")
    if promo_type == "bundle":
        return True
    if promo_type != "free_shipping":
        return False
    tail = normalize(text[match.start :], "basic").text
    term = normalize(match.term, "basic").text
    return term in FREE_OFFER_PHRASES or tail.startswith(FREE_OFFER_PHRASES)


def _suggestions(rule: EffectiveRule) -> dict[str, str]:
    raw = rule.params.get("replacementSuggestions") or {}
    return {normalize_term(str(k), "basic"): str(v) for k, v in raw.items()}


def evaluate(rule: EffectiveRule, ctx: EvalContext) -> Outcome:
    unless = rule.params.get("unless", "none")
    if unless == "valid_halal_certificate" and halal_valid_on(ctx.product, ctx.at):
        return Outcome(status="pass")
    fields = rule.params.get("fields") or []
    subjects = ctx.texts_for(fields)
    if not subjects:
        return Outcome.na(None)
    compiled = lexicons_for(rule, ctx.rules.lexicons)
    suggestions = _suggestions(rule)
    out = Outcome()
    for path, text in subjects:
        lang = field_lang(path)
        matches: list[Match] = []
        for lex in compiled:
            if lang is not None and lex.lang not in ("any", lang):
                continue
            matches.extend(find_matches(text, lex))
        for match in longest(matches):
            if unless == "promo_matches_free_offer" and _free_offer(ctx, text, match):
                continue
            quote = text[match.start : match.end]
            suggestion = suggestions.get(normalize_term(match.term, "basic")) or suggestions.get(
                normalize_term(quote, "basic")
            )
            out.findings.append(
                make_finding(
                    rule,
                    path,
                    evidence={"quote": quote, "start": match.start, "end": match.end},
                    params={"term": quote, "field": path},
                    suggestion=suggestion,
                )
            )
    return out.settle()
