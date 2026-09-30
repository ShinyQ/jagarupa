"""Required disclaimer evaluator (T034, research R7).

At pre-check and copy: computes the required disclaimers as exact filled strings (typed
placeholders from `brief.*`, `profile.*` and `pack.*` only, ID and EN locale formatting, English
supplement only when English is selected, channel exclusions such as UL-01 on marketplace main
images) plus the `ai_label` directive; a missing placeholder value is a finding on the rule naming
the field (`missingField`). At in-loop and final: verifies each required string in the OCR text of
the composed asset under the disclaimer's `ocrProfile`. The strings never go through a model."""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from typing import TYPE_CHECKING, Any

from app.rules.evaluators.base import EvalContext, Outcome
from app.rules.findings import make_finding

if TYPE_CHECKING:
    from app.rules.resolve import EffectiveRule

MONTHS = {
    "id": [
        "Januari", "Februari", "Maret", "April", "Mei", "Juni",
        "Juli", "Agustus", "September", "Oktober", "November", "Desember",
    ],
    "en": [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    ],
}  # fmt: skip
_PUNCT = re.compile(r"[^\w]", re.UNICODE)
_WS = re.compile(r"\s+")


def _path(data: Any, dotted: str) -> Any:
    node = data
    for part in dotted.split("."):
        if isinstance(node, dict):
            node = node.get(part)
        else:
            node = getattr(node, part, None)
        if node is None:
            return None
    return node


def _profile_value(ctx: EvalContext, key: str) -> Any:
    shown = ctx.brief.get("showRegistration") or "none"
    regs = ctx.product.get("registrations") or []
    halal = ctx.product.get("halal") or {}
    special = {
        "registrationNumber": next((r.get("number") for r in regs if r.get("type") == shown), None),
        "registrationType": shown if shown != "none" else None,
        "halalValidUntil": halal.get("expiresAt"),
        "businessName": (ctx.profile or {}).get("name"),
    }
    if key in special:
        return special[key]
    return _path(ctx.profile, key)


def _pack_value(ctx: EvalContext, key: str) -> Any:
    param = ctx.rules.parameters.get(key) or {}
    kind = param.get("type")
    if kind == "date":
        return param.get("string") or param.get("effectiveFrom")
    if kind in ("percent", "number"):
        return param.get("number")
    if kind == "boolean":
        return param.get("boolean")
    return param.get("string")


def format_value(value: Any, kind: str, lang: str) -> str:
    if kind == "date":
        d = value if isinstance(value, date) else date.fromisoformat(str(value)[:10])
        return f"{d.day} {MONTHS[lang][d.month - 1]} {d.year}"
    if kind == "money":
        amount = f"{int(value):,}"
        return "Rp" + (amount.replace(",", ".") if lang == "id" else amount)
    if kind == "percent":
        number = float(value)
        return f"{int(number) if number.is_integer() else number}%"
    if kind == "int":
        return str(int(value))
    return str(value)


def render(
    disclaimer: dict[str, Any], lang: str, ctx: EvalContext
) -> tuple[str | None, str | None]:
    """(filled text, missing field)."""
    template = str((disclaimer.get("text") or {}).get(lang) or "")
    values: dict[str, str] = {}
    for ph in disclaimer.get("placeholders") or []:
        source, _, key = ph["from"].partition(".")
        if source == "brief":
            raw = _path(ctx.brief, key)
        elif source == "profile":
            raw = _profile_value(ctx, key)
        else:
            raw = _pack_value(ctx, key)
        if raw in (None, ""):
            return None, ph["from"]
        try:
            values[ph["name"]] = format_value(raw, ph["type"], lang)
        except (TypeError, ValueError):
            return None, ph["from"]
    text = template
    for name, value in values.items():
        text = text.replace("{" + name + "}", value)
    return text, None


def _applies(item: dict[str, Any], flags: set[str]) -> bool:
    when = item.get("when", "always")
    wanted = set(item.get("flags") or [])
    if when == "flags_any":
        return bool(wanted & flags)
    if when == "flags_all":
        return wanted <= flags
    return True


def required(rule: EffectiveRule, ctx: EvalContext) -> tuple[list[dict[str, Any]], list[str]]:
    """(required disclaimers, missing fields) for the brief."""
    out: list[dict[str, Any]] = []
    missing: list[str] = []
    for item in rule.params.get("items") or []:
        if not _applies(item, ctx.flags):
            continue
        disclaimer = ctx.rules.disclaimers.get(item["disclaimerId"])
        if disclaimer is None:
            missing.append(f"pack.{item['disclaimerId']}")
            continue
        excluded = set(item.get("channelsExcluded") or [])
        channels = [c for c in ctx.channels if c not in excluded]
        if ctx.channels and not channels:
            continue
        langs = ["id"]
        if item.get("languages", "id_required_en_supplement") == "id_required_en_supplement":
            if "en" in ctx.languages:
                langs.append("en")
        for lang in langs:
            text, gap = render(disclaimer, lang, ctx)
            if gap is not None:
                missing.append(gap)
                break
            entry: dict[str, Any] = {
                "ruleId": rule.id,
                "disclaimerId": disclaimer["id"],
                "lang": lang,
                "text": text,
                "placement": disclaimer["placement"],
                "ocrProfile": disclaimer["ocrProfile"],
                "packId": disclaimer["packId"],
                "packVersion": disclaimer["packVersion"],
            }
            if lang == "en":
                entry["supplement"] = True
            if disclaimer.get("alsoInCaption"):
                entry["alsoInCaption"] = True
            if excluded and channels:
                entry["channels"] = channels
            out.append(entry)
    return out, list(dict.fromkeys(missing))


def ocr_key(text: str, profile: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").casefold()
    if profile == "exact":
        return _WS.sub(" ", text).strip()
    text = _WS.sub("", text)
    if profile == "exact_ws_punct":
        text = _PUNCT.sub("", text)
    return text


def evaluate(rule: EffectiveRule, ctx: EvalContext) -> Outcome:
    items, missing = required(rule, ctx)
    out = Outcome(required_disclaimers=items)
    for gap in missing:
        out.findings.append(
            make_finding(
                rule,
                gap.split(".", 1)[0] if gap.startswith("pack.") else gap,
                evidence={"missingField": gap},
                params={"missingField": gap},
            )
        )
        out.reason = "missing_input"
    ai_items = [d for d in items if d["placement"] == "label" and not d.get("supplement")]
    for d in ai_items[:1]:
        directive: dict[str, Any] = {"type": "ai_label", "ruleId": rule.id}
        if d.get("channels"):
            directive["channels"] = d["channels"]
        out.directives.append(directive)
    if ctx.stage in ("in_loop", "final"):
        ocr = {p: t for p, t in ctx.texts.items() if p.startswith("ocr")}
        if not ocr:
            return Outcome(
                status="not_evaluated",
                reason="missing_input",
                required_disclaimers=items,
                directives=out.directives,
            )
        for d in items:
            for path, text in ocr.items():
                channel = path.split(".", 1)[1] if "." in path else None
                if channel and d.get("channels") and channel not in d["channels"]:
                    continue
                if ocr_key(d["text"], d["ocrProfile"]) not in ocr_key(text, d["ocrProfile"]):
                    out.findings.append(
                        make_finding(
                            rule,
                            path,
                            evidence={"expected": d["text"], "found": "missing"},
                            params={"disclaimerId": d["disclaimerId"]},
                        )
                    )
    return out.settle()
