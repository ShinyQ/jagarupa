"""Deterministic copy checks for the Copywriter (FR-053, FR-054, research R11).

`check_copy` never calls a model. Violation codes are `code` or `code:detail` strings; the
`as_doc()` block matches the `checks` field of the `campaign_copy` doc (data-model section 4).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

from app.campaign.config import banned_phrases_copy

EM_DASH = "\u2014"
EN_DASH = "\u2013"
ALLOWED_PLACEHOLDERS: frozenset[str] = frozenset(
    {"harga", "harga_promo", "periode", "no_registrasi"}
)
DEFAULT_LIMITS: dict[str, int] = {"captionWords": 60, "exclamations": 1, "hashtagsMax": 5}

_PLACEHOLDER = re.compile(r"\{([a-zA-Z0-9_]+)\}")
_RAW_PRICE = re.compile(
    r"\bRp\.?\s?\d|\b\d{1,3}(?:[.,]\d{3})+\s?(?:rupiah|idr)\b|\b\d+\s?(?:rb|ribu|k)\b",
    re.IGNORECASE,
)
_EN_DASH_AS_RANGE = re.compile(r"\d\s?\u2013\s?\d")
_WORD = re.compile(r"[\w'{}]+", re.UNICODE)
# Sapaan groups: one brand sapaan per group; any other group used in the copy is a mismatch.
_SAPAAN_GROUPS: dict[str, tuple[str, ...]] = {
    "kak": ("kak", "kakak", "ka"),
    "kamu": ("kamu",),
    "anda": ("anda",),
    "sis": ("sis", "sist", "sista"),
    "gan": ("gan", "agan", "juragan"),
    "bunda": ("bunda", "bun", "moms", "mom"),
    "lo": ("lo", "lu", "elo", "loe", "elu"),
}
_FIELDS = ("headline", "caption", "cta")


def seed_banned(lang: str) -> list[str]:
    """Seed banned phrases for one language (used until the 008 rules pack is installed)."""
    return list(banned_phrases_copy().get(lang, []))


def _is_emoji(ch: str) -> bool:
    cp = ord(ch)
    if 0x1F000 <= cp <= 0x1FAFF or 0x2600 <= cp <= 0x27BF or 0x1F900 <= cp <= 0x1F9FF:
        return True
    return unicodedata.category(ch) == "So" and cp > 0x2000


def count_emoji(text: str) -> int:
    return sum(1 for ch in text if _is_emoji(ch))


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _fact_found(fact: str, haystack: str) -> bool:
    norm = _normalize(fact)
    if not norm:
        return False
    if norm in haystack:
        return True
    tokens = [t for t in norm.split() if len(t) >= 3]
    words = set(haystack.split())
    return bool(tokens) and all(t in words for t in tokens)


def _phrase_re(phrase: str) -> re.Pattern[str]:
    return re.compile(r"(?<![\w])" + re.escape(phrase.lower()) + r"(?![\w])")


@dataclass
class CopyCheckResult:
    violations: list[str] = field(default_factory=list)
    banned_phrases: list[str] = field(default_factory=list)
    em_dash: int = 0
    exclamations: int = 0
    words: int = 0
    emoji: int = 0
    facts_found: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.violations

    def as_doc(self) -> dict[str, Any]:
        return {
            "bannedPhrases": list(self.banned_phrases),
            "emDash": self.em_dash,
            "exclamations": self.exclamations,
            "words": self.words,
            "emoji": self.emoji,
            "factsFound": list(self.facts_found),
        }


def check_copy(
    variant: dict[str, Any],
    *,
    facts: list[str],
    banned: list[str],
    brand_banned: list[str],
    limits: dict[str, Any],
    emoji_budget: int,
    sapaan: str | None,
    lang: str,
) -> CopyCheckResult:
    """Check one `CopyVariant` dict (`headline`, `caption`, `cta`, `hashtags`, `placeholders`)."""
    lim = {**DEFAULT_LIMITS, **{k: v for k, v in (limits or {}).items() if v is not None}}
    res = CopyCheckResult()
    parts = [str(variant.get(f) or "") for f in _FIELDS]
    hashtags = [str(h) for h in variant.get("hashtags") or []]
    body = "\n".join(parts)
    everything = "\n".join([body, *hashtags])
    lowered = everything.lower()

    for phrase in list(
        dict.fromkeys(p.strip() for p in [*banned, *brand_banned] if p and p.strip())
    ):
        if _phrase_re(phrase).search(lowered):
            res.banned_phrases.append(phrase)
            res.violations.append(f"banned_phrase:{phrase}")

    res.em_dash = everything.count(EM_DASH)
    if res.em_dash:
        res.violations.append("em_dash")
    en_dashes = everything.count(EN_DASH) - len(_EN_DASH_AS_RANGE.findall(everything))
    if en_dashes > 0:
        res.em_dash += en_dashes
        res.violations.append("en_dash")

    res.exclamations = body.count("!")
    if res.exclamations > int(lim["exclamations"]):
        res.violations.append("exclamations")

    res.words = len(_WORD.findall(str(variant.get("caption") or "")))
    if res.words > int(lim["captionWords"]):
        res.violations.append("caption_words")

    if len(hashtags) > int(lim["hashtagsMax"]):
        res.violations.append("hashtags")

    res.emoji = count_emoji(everything)
    if res.emoji > max(0, int(emoji_budget)):
        res.violations.append("emoji_budget")

    haystack = _normalize(body)
    res.facts_found = [f for f in facts if _fact_found(f, haystack)]
    required = min(2, len([f for f in facts if _normalize(f)]))
    if len(res.facts_found) < required:
        res.violations.append("facts_missing")

    declared = {str(p).strip("{}") for p in variant.get("placeholders") or []}
    for name in dict.fromkeys(_PLACEHOLDER.findall(everything)):
        if name not in ALLOWED_PLACEHOLDERS:
            res.violations.append(f"unknown_placeholder:{name}")
        elif declared and name not in declared:
            res.violations.append(f"undeclared_placeholder:{name}")
    if _RAW_PRICE.search(_PLACEHOLDER.sub(" ", everything)):
        res.violations.append("raw_price")

    if lang == "id" and sapaan:
        own = next(
            (
                g
                for g, forms in _SAPAAN_GROUPS.items()
                if sapaan.lower() in forms or sapaan.lower() == g
            ),
            None,
        )
        words = set(re.findall(r"\w+", lowered))
        for group, forms in _SAPAAN_GROUPS.items():
            if group == own:
                continue
            hit = next((f for f in forms if f in words), None)
            if hit:
                res.violations.append(f"sapaan_mismatch:{hit}")

    res.violations = list(dict.fromkeys(res.violations))
    return res
