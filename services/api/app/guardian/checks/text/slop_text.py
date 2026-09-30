"""Slop copy checks at the final stage (T049, doc 20 SLP-T05 to SLP-T08).

`SLP-T05` specificity (facts from the brief found in the copy vs evaluative adjectives),
`SLP-T06` register consistency (no mixing of the Anda set with the kamu or kak set), `SLP-T08`
variant repetition (max 3-gram Jaccard between variants and against the brand's last 10
captions). `SLP-T07` (translationese) is judged inside the vision call. Lexicons are data
(`config/guardian_text.yaml`). 006 copy-stage findings for the same copy version are reused by
the engine and never duplicated here.
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any

from app.guardian.checks.base import CheckContext, CheckOutcome, Params, outcome
from app.guardian.definition import CONFIG, read_yaml

_WORD = re.compile(r"[0-9a-zA-Z\u00c0-\u024f]+")


@lru_cache
def lexicon() -> dict[str, Any]:
    return read_yaml(CONFIG / "guardian_text.yaml")


def words(text: str) -> list[str]:
    return [w.lower() for w in _WORD.findall(text or "")]


def _has(text: str, term: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(term.lower()) + r"(?!\w)", text.lower()) is not None


def specificity(cx: CheckContext, params: Params) -> CheckOutcome:
    text = " ".join(cx.copy_texts)
    if not text.strip():
        return outcome("SLP-T05", "skipped")
    facts = 0
    for fact in cx.brief_facts:
        tokens = [t for t in words(fact) if len(t) > 2 or t.isdigit()]
        if tokens and any(_has(text, t) for t in tokens):
            facts += 1
    facts += len({n for n in re.findall(r"\d[\d.,]*", text)})
    lex = lexicon().get("adjectives") or {}
    adjectives = sum(1 for term in [*lex.get("id", []), *lex.get("en", [])] if _has(text, term))
    ratio = adjectives / max(facts, 1)
    failed = facts < params.get("factsMin", 2) or ratio > params.get("adjPerFactMax", 1.5)
    return outcome(
        "SLP-T05",
        "fail" if failed else "pass",
        metrics={"facts": float(facts), "adjectives": float(adjectives), "ratio": round(ratio, 4)},
        params={"facts": facts},
    )


def register_consistency(cx: CheckContext, params: Params) -> CheckOutcome:
    text = " ".join(cx.copy_texts)
    if not text.strip():
        return outcome("SLP-T06", "skipped")
    sets = lexicon().get("registers") or {}
    found = [name for name, terms in sets.items() if any(_has(text, t) for t in terms)]
    failed = len(found) > params.get("maxRegisters", 1)
    return outcome(
        "SLP-T06", "fail" if failed else "pass", metrics={"registers": float(len(found))}
    )


def trigrams(text: str) -> set[tuple[str, ...]]:
    tokens = words(text)
    return {tuple(tokens[i : i + 3]) for i in range(len(tokens) - 2)}


def jaccard(a: set[Any], b: set[Any]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def repetition(cx: CheckContext, params: Params) -> CheckOutcome:
    variants = [t for t in cx.copy_texts if len(words(t)) >= 3]
    if not variants:
        return outcome("SLP-T08", "skipped")
    grams = [trigrams(t) for t in variants]
    history = [trigrams(t) for t in cx.recent_captions[:10]]
    worst = 0.0
    for i, g in enumerate(grams):
        for other in grams[i + 1 :]:
            worst = max(worst, jaccard(g, other))
        for h in history:
            worst = max(worst, jaccard(g, h))
    failed = worst > params.get("jaccardMax", 0.35)
    return outcome(
        "SLP-T08",
        "fail" if failed else "pass",
        metrics={"jaccard": round(worst, 4)},
        params={"jaccard": round(worst, 2)},
    )


TEXT_CHECKS = {"SLP-T05": specificity, "SLP-T06": register_consistency, "SLP-T08": repetition}
