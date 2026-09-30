"""Profile registration evaluator (T025): the display type must be on file for the product, a
registration number written in the text must match the profile, and BPOM is never shown or
claimed when only P-IRT is on file. Also builds the `registration_text` directive (exact text
from the profile, never from the model)."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from app.rules.evaluators.base import EvalContext, Outcome
from app.rules.findings import make_finding

if TYPE_CHECKING:
    from app.rules.resolve import EffectiveRule

DISPLAY_TEXT = {
    "PIRT": "P-IRT No. {number}",
    "BPOM_MD": "BPOM RI MD {number}",
    "BPOM_ML": "BPOM RI ML {number}",
    "BPOM_NA": "BPOM NA{number}",
}
NUMBER = re.compile(
    r"(?<![\w])(?:p-?irt(?:\s*no\.?)?\s*:?\s*(?P<pirt>\d{12,15})"
    r"|(?:bpom\s*(?:ri\s*)?)?(?P<kind>md|ml)\s*(?P<md>\d{12,15})"
    r"|na\s*(?P<na>\d{11,13}))(?![\w])",
    re.IGNORECASE,
)
BPOM_WORD = re.compile(r"(?<!\w)bpom(?!\w)", re.IGNORECASE)


def registrations(ctx: EvalContext) -> list[dict[str, str]]:
    return [
        {"type": str(r.get("type")), "number": str(r.get("number") or "")}
        for r in (ctx.product.get("registrations") or [])
        if r.get("type")
    ]


def registration_directive(rule: EffectiveRule, ctx: EvalContext) -> dict[str, Any] | None:
    shown = ctx.brief.get("showRegistration") or "none"
    if shown == "none":
        return None
    wanted = set(rule.params.get("registrationTypes") or [])
    if wanted and shown not in wanted:
        return None
    match = next((r for r in registrations(ctx) if r["type"] == shown and r["number"]), None)
    if match is None:
        return None
    text = DISPLAY_TEXT.get(shown, "{number}").format(number=match["number"])
    return {"type": "registration_text", "ruleId": rule.id, "text": text[:80]}


def _verify_ocr(rule: EffectiveRule, ctx: EvalContext, text: str, out: Outcome) -> None:
    """Final gate: the exact registration text must be readable in the composed asset (OCR,
    whitespace and punctuation noise tolerated like `exact_ws_punct`)."""
    from app.rules.evaluators.required_disclaimer import ocr_key

    ocr = {p: t for p, t in ctx.texts.items() if p.startswith("ocr")}
    if not ocr:
        out.status, out.reason = "not_evaluated", "missing_input"
        return
    wanted = ocr_key(text, "exact_ws_punct")
    for path, found in ocr.items():
        if wanted not in ocr_key(found, "exact_ws_punct"):
            out.findings.append(
                make_finding(
                    rule,
                    path,
                    evidence={"expected": text, "found": "missing"},
                    params={"type": ctx.brief.get("showRegistration") or ""},
                )
            )


def _digits(value: str) -> str:
    return re.sub(r"\D", "", value or "")


def evaluate(rule: EffectiveRule, ctx: EvalContext) -> Outcome:
    checks = set(rule.params.get("checks") or [])
    wanted = set(rule.params.get("registrationTypes") or [])
    on_file = registrations(ctx)
    types = {r["type"] for r in on_file}
    shown = ctx.brief.get("showRegistration") or "none"
    out = Outcome()
    applies = shown != "none" and (not wanted or shown in wanted)
    if "display_type_on_file" in checks and applies:
        if shown not in types:
            out.findings.append(
                make_finding(
                    rule,
                    "showRegistration",
                    evidence={"expected": shown, "found": ",".join(sorted(types)) or "none"},
                    params={"type": shown},
                )
            )
        else:
            directive = registration_directive(rule, ctx)
            if directive:
                out.directives.append(directive)
                if ctx.stage == "final":
                    _verify_ocr(rule, ctx, directive["text"], out)
    if "number_in_text_matches_profile" in checks:
        numbers = {_digits(r["number"]) for r in on_file if r["number"]}
        for path, text in ctx.texts.items():
            for m in NUMBER.finditer(text or ""):
                found = m.group("pirt") or m.group("md") or m.group("na") or ""
                if _digits(found) not in numbers:
                    out.findings.append(
                        make_finding(
                            rule,
                            path,
                            evidence={
                                "quote": m.group()[:160],
                                "start": m.start(),
                                "end": m.end(),
                                "expected": "on_file",
                                "found": m.group()[:300],
                            },
                            params={"type": shown if shown != "none" else "unknown"},
                        )
                    )
    if "no_bpom_when_pirt_only" in checks and types == {"PIRT"}:
        if shown.startswith("BPOM"):
            out.findings.append(
                make_finding(
                    rule,
                    "showRegistration",
                    evidence={"expected": "PIRT", "found": shown},
                    params={"type": shown},
                )
            )
        for path, text in ctx.texts.items():
            m = BPOM_WORD.search(text or "")
            if m:
                out.findings.append(
                    make_finding(
                        rule,
                        path,
                        evidence={"quote": m.group(), "start": m.start(), "end": m.end()},
                        params={"type": "BPOM"},
                    )
                )
    return out.settle()
