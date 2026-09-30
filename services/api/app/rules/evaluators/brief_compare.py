"""Brief comparison evaluator (T024): discounts, prices and promo periods written in text must
match the typed brief values (UU PK 8/1999 Pasal 9 and 10); findings carry expected and found."""

from __future__ import annotations

import re
from datetime import date
from typing import TYPE_CHECKING, Any

from app.rules.evaluators.base import EvalContext, Outcome
from app.rules.findings import make_finding

if TYPE_CHECKING:
    from app.rules.resolve import EffectiveRule

PERCENT = re.compile(r"(?<![\w.,])(\d{1,3})(?:[.,]\d+)?\s?%")
PRICE = re.compile(
    r"(?:\brp\.?\s?(?P<rp>\d{1,3}(?:[.,]\d{3})+|\d+)(?:\s?(?P<rpk>rb|ribu|k|jt|juta))?)"
    r"|(?:(?<![\w.,])(?P<num>\d{1,4})\s?(?P<unit>rb|ribu|k|jt|juta)\b)",
    re.IGNORECASE,
)
DISCOUNT_CONTEXT = re.compile(
    r"diskon|disc|discount|off\b|potongan|potong|hemat|cashback|sale|turun|save", re.IGNORECASE
)
MONTHS = {
    "jan": 1, "januari": 1, "january": 1,
    "feb": 2, "februari": 2, "february": 2,
    "mar": 3, "maret": 3, "march": 3,
    "apr": 4, "april": 4,
    "mei": 5, "may": 5,
    "jun": 6, "juni": 6, "june": 6,
    "jul": 7, "juli": 7, "july": 7,
    "agu": 8, "agt": 8, "agustus": 8, "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "okt": 10, "oktober": 10, "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "des": 12, "desember": 12, "dec": 12, "december": 12,
}  # fmt: skip
DAY_MONTH_NAME = re.compile(
    r"(?<!\w)(\d{1,2})\s+(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)
DAY_MONTH_NUM = re.compile(r"(?<![\w.,/])(\d{1,2})[/.-](\d{1,2})(?![\w/]|[.-]\d)")
UNIT = {"rb": 1_000, "ribu": 1_000, "k": 1_000, "jt": 1_000_000, "juta": 1_000_000}


def _amount(m: re.Match[str]) -> int | None:
    raw = m.group("rp") or m.group("num")
    unit = (m.group("rpk") or m.group("unit") or "").lower()
    if raw is None:
        return None
    value = int(re.sub(r"[.,]", "", raw))
    return value * UNIT.get(unit, 1)


def expected_percent(promo: dict[str, Any]) -> float | None:
    if promo.get("type") == "percent_discount" and promo.get("percent") is not None:
        return float(promo["percent"])
    normal, price = promo.get("normalPriceIdr"), promo.get("promoPriceIdr")
    if normal and price is not None and normal > price:
        return (normal - price) * 100.0 / normal
    return None


def _prices(brief: dict[str, Any]) -> set[int]:
    promo = brief.get("promo") or {}
    return {
        int(v)
        for v in (brief.get("priceIdr"), promo.get("normalPriceIdr"), promo.get("promoPriceIdr"))
        if v is not None
    }


def _check_discounts(rule: EffectiveRule, ctx: EvalContext, path: str, text: str, out: Outcome):
    expected = expected_percent(ctx.promo)
    tolerance = float(rule.params.get("tolerancePercentPoints") or 0) + 0.5
    for m in PERCENT.finditer(text):
        found = int(m.group(1))
        window = text[max(0, m.start() - 24) : m.end() + 12]
        if found >= 100 or not DISCOUNT_CONTEXT.search(window):
            continue
        if expected is not None and abs(found - expected) <= tolerance:
            continue
        out.findings.append(
            make_finding(
                rule,
                path,
                evidence={
                    "quote": m.group(),
                    "start": m.start(),
                    "end": m.end(),
                    "expected": f"{round(expected)}%" if expected is not None else "none",
                    "found": f"{found}%",
                },
                params={
                    "expected": f"{round(expected)}%" if expected is not None else "-",
                    "found": f"{found}%",
                },
            )
        )


def _check_prices(rule: EffectiveRule, ctx: EvalContext, path: str, text: str, out: Outcome):
    allowed = _prices(ctx.brief)
    for m in PRICE.finditer(text):
        value = _amount(m)
        if value is None or value in allowed:
            continue
        out.findings.append(
            make_finding(
                rule,
                path,
                evidence={
                    "quote": m.group().strip(),
                    "start": m.start(),
                    "end": m.end(),
                    "expected": ",".join(str(v) for v in sorted(allowed)) or "none",
                    "found": str(value),
                },
                params={"found": m.group().strip()},
            )
        )


def _in_period(day: int, month: int, start: date, end: date) -> bool:
    for year in {start.year, end.year}:
        try:
            candidate = date(year, month, day)
        except ValueError:
            continue
        if start <= candidate <= end:
            return True
    return False


def _check_period(rule: EffectiveRule, ctx: EvalContext, path: str, text: str, out: Outcome):
    start, end = ctx.promo.get("startDate"), ctx.promo.get("endDate")
    if not start or not end:
        return
    start_d, end_d = date.fromisoformat(str(start)[:10]), date.fromisoformat(str(end)[:10])
    hits: list[tuple[re.Match[str], int, int]] = []
    for m in DAY_MONTH_NAME.finditer(text):
        hits.append((m, int(m.group(1)), MONTHS[m.group(2).lower()]))
    for m in DAY_MONTH_NUM.finditer(text):
        day, month = int(m.group(1)), int(m.group(2))
        if day == month:
            # Double dates name shopping days (11.11, 12.12), not promo periods.
            continue
        hits.append((m, day, month))
    for m, day, month in hits:
        if not (1 <= month <= 12 and 1 <= day <= 31) or _in_period(day, month, start_d, end_d):
            continue
        out.findings.append(
            make_finding(
                rule,
                path,
                evidence={
                    "quote": m.group(),
                    "start": m.start(),
                    "end": m.end(),
                    "expected": f"{start_d.isoformat()}..{end_d.isoformat()}",
                    "found": m.group(),
                },
                params={"found": m.group()},
            )
        )


def evaluate(rule: EffectiveRule, ctx: EvalContext) -> Outcome:
    compare = rule.params.get("compare")
    subjects = ctx.texts_for(rule.params.get("fields") or [])
    if not subjects:
        return Outcome.na(None)
    out = Outcome()
    for path, text in subjects:
        if compare in ("discount_matches_promo", "numbers_match_brief"):
            _check_discounts(rule, ctx, path, text, out)
        if compare == "numbers_match_brief":
            _check_prices(rule, ctx, path, text, out)
        if compare == "period_matches_promo":
            _check_period(rule, ctx, path, text, out)
    return out.settle()
