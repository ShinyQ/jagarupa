"""Code validation of the Brief agent's proposal (T035, FR-025 to FR-030, research R8).

Nothing the model says reaches the form unchecked: quotes must be verbatim substrings of the
transcript, product ids must be in the caller tenant's list (cross-checked with RapidFuzz), enums
must be in the current catalogs, amounts are re-read from the quote (Indonesian number words and
slang, ambiguous readings highlighted), dates are ISO in Asia/Jakarta, halal and registration
requests are checked against the regulated data on file, and requests the brief cannot express
are listed as not usable. The result is a partial CampaignBrief plus one state per field.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any, get_args

from app.campaign.models import Occasion
from app.voice import highlights
from app.voice.config import VoiceConfig
from app.voice.mapping import MappingInputs
from app.voice.models import BriefMapping

UNITS = {
    "nol": 0,
    "satu": 1,
    "dua": 2,
    "tiga": 3,
    "empat": 4,
    "lima": 5,
    "enam": 6,
    "tujuh": 7,
    "delapan": 8,
    "sembilan": 9,
}
SPECIAL = {"sepuluh": 10, "sebelas": 11, "seratus": 100}
NOT_USABLE_REASON = {
    "real_person": "voice.notUsable.real_person",
    "second_product": "voice.notUsable.second_product",
    "publishing": "voice.notUsable.publishing",
    "scene_description": "voice.notUsable.scene_description",
    "image_engine": "voice.notUsable.image_engine",
    "style_request": "voice.notUsable.style_request",
    "halal_without_certificate": "voice.notUsable.halal_without_certificate",
    "registration_not_on_file": "voice.notUsable.registration_not_on_file",
    "too_many_items": "voice.notUsable.too_many_items",
    "other": "voice.notUsable.other",
}


def brief_occasions() -> tuple[str, ...]:
    """Occasion ids the merged CampaignBrief accepts (006 plus later patches such as 014)."""
    return tuple(get_args(Occasion))


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


def quote_span(transcript: str, quote: str) -> tuple[int, int] | None:
    """Span of a verbatim quote in the transcript (case and whitespace insensitive)."""
    q = _norm(quote).strip(" .,!?")
    if not q:
        return None
    pattern = r"\s+".join(re.escape(part) for part in q.split(" "))
    found = re.search(pattern, transcript, flags=re.IGNORECASE)
    return (found.start(), found.end()) if found else None


# Amounts ----------------------------------------------------------------------------------


_DIGITS = re.compile(r"(\d{1,3}(?:\.\d{3})+|\d+(?:,\d+)?)\s*([a-z]+)?")


def _multiplier(word: str | None, words: dict[str, tuple[str, int]]) -> int | None:
    if not word:
        return None
    found = words.get(word)
    return found[1] if found and found[0] == "multiplier" else None


def _words_value(tokens: list[str]) -> int | None:
    """Value of a formal Indonesian number phrase below one thousand."""
    value, got, i = 0, False, 0
    while i < len(tokens):
        tok = tokens[i]
        nxt = tokens[i + 1] if i + 1 < len(tokens) else None
        if tok in SPECIAL:
            value += SPECIAL[tok]
            got, i = True, i + 1
        elif tok == "se" and nxt in ("belas", "puluh", "ratus"):
            value += {"belas": 11, "puluh": 10, "ratus": 100}[nxt]
            got, i = True, i + 2
        elif tok in UNITS:
            unit = UNITS[tok]
            if nxt == "belas":
                value, i = value + 10 + unit, i + 2
            elif nxt == "puluh":
                value, i = value + unit * 10, i + 2
            elif nxt == "ratus":
                value, i = value + unit * 100, i + 2
            else:
                value, i = value + unit, i + 1
            got = True
        else:
            break
    return value if got else None


def parse_amounts(quote: str, words: dict[str, tuple[str, int]]) -> list[int]:
    """Plausible whole-Rupiah readings of a spoken amount (more than one means ambiguous)."""
    text = _norm(quote)
    readings: list[int] = []
    for token, amount in ((w, v) for w, (k, v) in words.items() if k == "amount"):
        if re.search(rf"(?<!\w){re.escape(token)}(?!\w)", text):
            readings.append(amount)
    digit = _DIGITS.search(text)
    if digit:
        raw, unit = digit.group(1), digit.group(2)
        number = float(raw.replace(".", "").replace(",", "."))
        mult = _multiplier(unit, words) or 1
        readings.append(int(round(number * mult)))
    else:
        tokens = re.findall(r"[a-z]+", text)
        unit_names = set(UNITS)
        for i in range(len(tokens) - 1):
            a, b = tokens[i], tokens[i + 1]
            after = tokens[i + 2] if i + 2 < len(tokens) else None
            if a in unit_names and b in unit_names and after not in ("belas", "puluh", "ratus"):
                mult = _multiplier(after, words)
                colloquial = UNITS[a] * 10 + UNITS[b]
                if mult:
                    readings.extend(
                        [colloquial * mult, int(round((UNITS[a] + UNITS[b] / 10) * mult))]
                    )
                else:
                    readings.append(colloquial)
                break
        else:
            for i, tok in enumerate(tokens):
                if tok in UNITS or tok in SPECIAL or tok == "se":
                    j = i
                    while j < len(tokens) and (
                        tokens[j] in UNITS
                        or tokens[j] in SPECIAL
                        or tokens[j] in ("se", "belas", "puluh", "ratus")
                    ):
                        j += 1
                    value = _words_value(tokens[i:j])
                    mult = _multiplier(tokens[j] if j < len(tokens) else None, words)
                    if value is not None:
                        readings.append(value * (mult or 1))
                    break
            else:
                for tok in tokens:
                    if tok in ("seribu", "sejuta"):
                        readings.append(1000 if tok == "seribu" else 1_000_000)
                        break
    return list(dict.fromkeys(r for r in readings if r >= 0))


def parse_percent(quote: str) -> list[int]:
    text = _norm(quote)
    digit = re.search(r"(\d{1,3})\s*(%|persen)", text) or re.search(r"(\d{1,3})", text)
    if digit:
        return [int(digit.group(1))]
    tokens = re.findall(r"[a-z]+", text)
    if "gocap" in tokens:
        return [50]
    value = _words_value([t for t in tokens if t != "persen"][:4])
    return [value] if value is not None else []


# Normalization ----------------------------------------------------------------------------


@dataclass
class Normalized:
    proposed_brief: dict[str, Any]
    field_states: list[dict[str, Any]]
    product_candidates: list[dict[str, Any]]
    not_usable: list[dict[str, Any]]
    values: dict[str, str] = field(default_factory=dict)


@dataclass
class Defaults:
    channels: list[str]
    preset_id: str = "auto"
    image_engine: str | None = None


class _Builder:
    def __init__(
        self,
        transcript: str,
        config: VoiceConfig,
        low_spans: list[tuple[int, int]],
    ) -> None:
        self.transcript = transcript
        self.config = config
        self.low_spans = low_spans
        self.states: list[dict[str, Any]] = []
        self.values: dict[str, str] = {}
        self.not_usable: list[dict[str, Any]] = []

    def verified(self, status: str, quote: str) -> tuple[str, str, tuple[int, int] | None]:
        """(status, quote, span): said or inferred values need a verbatim quote."""
        if status not in ("said", "inferred"):
            return status, "", None
        span = quote_span(self.transcript, quote)
        if span is None:
            return "missing", "", None
        return status, self.transcript[span[0] : span[1]], span

    def state(
        self,
        name: str,
        status: str,
        confidence: float,
        quote: str = "",
        span: tuple[int, int] | None = None,
        *,
        ambiguous: bool = False,
        value: Any = None,
    ) -> None:
        confidence = 1.0 if status == "from_settings" else float(confidence)
        if status == "missing":
            confidence = 0.0
        highlight, reason = highlights.decide(
            name,
            status,
            confidence,
            threshold=self.config.highlight_threshold,
            quote_span=span,
            low_spans=self.low_spans,
            ambiguous=ambiguous,
        )
        self.states.append(
            {
                "field": name,
                "status": status,
                "confidence": round(max(0.0, min(1.0, confidence)), 3),
                "quote": quote[:200],
                "highlight": highlight,
                "highlightReason": reason,
                "suggestion": False,
            }
        )
        if value is not None and status in ("said", "inferred"):
            self.values[name] = ", ".join(value) if isinstance(value, list) else str(value)

    def unusable(self, kind: str, quote: str) -> None:
        if len(self.not_usable) >= 10:
            return
        self.not_usable.append(
            {"kind": kind, "quote": quote[:200], "reasonKey": NOT_USABLE_REASON.get(kind, kind)}
        )


def _fuzzy(name: str, text: str) -> float:
    from rapidfuzz import fuzz

    return float(fuzz.partial_ratio(_norm(name), _norm(text)))


def _products(
    b: _Builder, mapping: BriefMapping, inputs: MappingInputs
) -> tuple[str | None, list[dict[str, Any]], dict[str, Any] | None]:
    cfg = b.config.product_match
    by_id = {p["skuClusterId"]: p for p in inputs.products}
    scored: dict[str, tuple[float, str]] = {}
    for cand in mapping.productCandidates:
        product = by_id.get(cand.skuClusterId)
        if product is None:
            continue
        span = quote_span(b.transcript, cand.quote)
        quote = b.transcript[span[0] : span[1]] if span else ""
        names = [product["name"], *(product.get("variants") or [])]
        best = max((_fuzzy(n, quote or b.transcript) for n in names), default=0.0)
        confidence = float(cand.confidence)
        if span is None or best < cfg.fuzzy_min:
            confidence *= 0.6
        scored[cand.skuClusterId] = (
            max(scored.get(cand.skuClusterId, (0.0, ""))[0], confidence),
            quote,
        )
    if not scored:
        for product in inputs.products:
            best = max(
                (
                    _fuzzy(n, b.transcript)
                    for n in [product["name"], *(product.get("variants") or [])]
                ),
                default=0.0,
            )
            if best >= cfg.fuzzy_min:
                scored[product["skuClusterId"]] = (round(best / 100 * 0.75, 3), "")
    ranked = sorted(scored.items(), key=lambda kv: (-kv[1][0], kv[0]))[: cfg.max_candidates]
    candidates = [
        {
            "skuClusterId": sku,
            "name": str(by_id[sku]["name"])[:80],
            "confidence": round(min(1.0, conf), 3),
            "cutoutReady": bool(by_id[sku].get("cutoutReady")),
        }
        for sku, (conf, _) in ranked
    ]
    if not ranked:
        b.state("product", "missing", 0.0)
        return None, candidates, None
    top_sku, (top_conf, top_quote) = ranked[0]
    second = ranked[1][1][0] if len(ranked) > 1 else 0.0
    accepted = top_conf >= cfg.accept and top_conf - second >= cfg.margin
    span = quote_span(b.transcript, top_quote) if top_quote else None
    if accepted:
        b.state("product", "said", top_conf, top_quote, span, value=by_id[top_sku]["name"])
        return top_sku, candidates, by_id[top_sku]
    b.state("product", "inferred", top_conf, top_quote, span, ambiguous=True)
    return None, candidates, None


def _enum(b: _Builder, name: str, out: Any, allowed: tuple[str, ...]) -> str | None:
    status, quote, span = b.verified(out.status, out.quote)
    value = out.value
    if status in ("said", "inferred") and value and value in allowed:
        b.state(name, status, out.confidence, quote, span, value=value)
        return value
    if status in ("said", "inferred") and value and value not in allowed:
        b.unusable("other", quote)
    b.state(name, "missing" if out.status != "not_supported" else "not_supported", 0.0)
    return None


def _amount(b: _Builder, name: str, out: Any) -> int | None:
    if out.value < 0:
        b.state(name, "missing", 0.0)
        return None
    status, quote, span = b.verified(out.status, out.quote)
    if status not in ("said", "inferred"):
        b.state(name, "missing", 0.0)
        return None
    readings = parse_amounts(quote, b.config.amount_words)
    value = int(out.value)
    ambiguous = len(readings) > 1
    if readings and value not in readings:
        value = readings[0]
        ambiguous = True
    b.state(name, status, out.confidence, quote, span, ambiguous=ambiguous, value=value)
    return value


def _date(b: _Builder, name: str, out: Any) -> str | None:
    if not out.value:
        b.state(name, "missing", 0.0)
        return None
    status, quote, span = b.verified(out.status, out.quote)
    try:
        date.fromisoformat(out.value)
    except ValueError:
        status = "missing"
    if status not in ("said", "inferred"):
        b.state(name, "missing", 0.0)
        return None
    # Spoken dates are always resolved against today, so they are shown for confirmation.
    b.state(name, "inferred", out.confidence, quote, span, value=out.value)
    return out.value


def _text(b: _Builder, name: str, out: Any) -> str | None:
    status, quote, span = b.verified(out.status, out.quote)
    value = out.value.strip()
    if status in ("said", "inferred") and value:
        b.state(name, status, out.confidence, quote, span, value=value)
        return value
    b.state(name, "missing", 0.0)
    return None


def _list(b: _Builder, name: str, out: Any, limit: int, *, verbatim: bool) -> list[str]:
    items: list[str] = []
    confidences: list[float] = []
    quotes: list[str] = []
    spans: list[tuple[int, int]] = []
    for item in out.items:
        span = quote_span(b.transcript, item.quote) or quote_span(b.transcript, item.value)
        if span is None:
            continue
        value = item.value.strip()[:80]
        if verbatim and quote_span(b.transcript, value) is None:
            value = b.transcript[span[0] : span[1]].strip(" .,!?")[:80]
        if not value or value.lower() in (i.lower() for i in items):
            continue
        if len(items) >= limit:
            b.unusable("too_many_items", b.transcript[span[0] : span[1]])
            continue
        items.append(value)
        confidences.append(float(item.confidence))
        quotes.append(b.transcript[span[0] : span[1]])
        spans.append(span)
    if items:
        start = min(s for s, _ in spans)
        end = max(e for _, e in spans)
        status = "inferred" if out.status == "inferred" else "said"
        b.state(name, status, min(confidences), "; ".join(quotes), (start, end), value=items)
    else:
        b.state(name, "missing", 0.0)
    return items


def normalize(
    mapping: BriefMapping,
    inputs: MappingInputs,
    *,
    config: VoiceConfig,
    defaults: Defaults,
    voice_brief_id: str,
    scan_findings: list[dict[str, Any]] | None = None,
    low_spans: list[tuple[int, int]] | None = None,
    touched: dict[str, str] | None = None,
) -> Normalized:
    b = _Builder(inputs.text, config, low_spans or [])
    brief: dict[str, Any] = {"schemaVersion": 1, "voiceBriefId": voice_brief_id}

    sku, candidates, product = _products(b, mapping, inputs)
    if sku:
        brief["productSkuClusterId"] = sku

    goal = _enum(b, "goal", mapping.goal, ("promo", "new_product", "occasion"))
    if goal is None:
        b.states[-1].update(
            status="from_settings", confidence=1.0, highlight=False, highlightReason="none"
        )
        goal = "promo"
    brief["goal"] = goal

    occasions = brief_occasions()
    occasion = _enum(b, "occasion", mapping.occasion, occasions)
    if occasion:
        brief["occasion"] = occasion
    if occasion == "local_event":
        label = _text(b, "occasionLabel", mapping.occasionLabel)
        if label:
            brief["occasionLabel"] = label[:40]
    else:
        b.state("occasionLabel", "missing", 0.0)

    promo_type = _enum(
        b,
        "promoType",
        mapping.promoType,
        ("none", "percent_discount", "price_cut", "free_shipping", "bundle"),
    )
    promo: dict[str, Any] = {"type": promo_type or "none"}
    percent = None
    if mapping.percent.value >= 0:
        status, quote, span = b.verified(mapping.percent.status, mapping.percent.quote)
        if status in ("said", "inferred"):
            readings = parse_percent(quote)
            percent = int(mapping.percent.value)
            ambiguous = bool(readings) and percent not in readings
            if ambiguous:
                percent = readings[0]
            b.state(
                "percent",
                status,
                mapping.percent.confidence,
                quote,
                span,
                ambiguous=ambiguous,
                value=percent,
            )
        else:
            b.state("percent", "missing", 0.0)
    else:
        b.state("percent", "missing", 0.0)
    normal = _amount(b, "normalPriceIdr", mapping.normalPriceIdr)
    promo_price = _amount(b, "promoPriceIdr", mapping.promoPriceIdr)
    start = _date(b, "startDate", mapping.startDate)
    end = _date(b, "endDate", mapping.endDate)
    headline = _text(b, "promoHeadline", mapping.promoHeadline)
    if promo_type is None and percent is not None:
        promo["type"] = "percent_discount"
    elif promo_type is None and promo_price is not None and normal is not None:
        promo["type"] = "price_cut"
    for key, value in (
        ("percent", percent),
        ("normalPriceIdr", normal),
        ("promoPriceIdr", promo_price),
        ("startDate", start),
        ("endDate", end),
        ("headline", headline[:80] if headline else None),
    ):
        if value is not None:
            promo[key] = value
    if promo["type"] == "none" and normal is not None:
        brief["priceIdr"] = normal
        promo.pop("normalPriceIdr", None)
    brief["promo"] = promo

    key_message = _text(b, "keyMessage", mapping.keyMessage)
    if key_message:
        brief["keyMessage"] = key_message[:120]

    catalog = set(inputs.channel_ids)
    said_channels = [
        i
        for i in mapping.channels.items
        if i.value in catalog and quote_span(b.transcript, i.quote)
    ]
    if said_channels:
        channels = list(dict.fromkeys(i.value for i in said_channels))[:8]
        quotes = [b.transcript[slice(*quote_span(b.transcript, i.quote))] for i in said_channels]
        b.state(
            "channels",
            "said",
            min(i.confidence for i in said_channels),
            "; ".join(quotes),
            value=channels,
        )
    else:
        channels = [c for c in defaults.channels if c in catalog][:8]
        b.state("channels", "from_settings" if channels else "missing", 1.0)
    brief["channels"] = channels

    facts = _list(b, "facts", mapping.facts, 5, verbatim=False)
    if facts:
        brief["facts"] = facts
    claims = _list(b, "claims", mapping.claims, 3, verbatim=True)
    # FR-027: every claim the scan found must reach the claims field or the not-usable list.
    for finding in scan_findings or []:
        quote = str((finding.get("evidence") or {}).get("quote") or "")
        if not quote or any(quote.lower() in c.lower() for c in claims):
            continue
        if len(claims) < 3:
            claims.append(quote[:80])
            if b.states[-1]["field"] == "claims" and b.states[-1]["status"] == "missing":
                b.states.pop()
                b.state("claims", "said", 1.0, quote, quote_span(b.transcript, quote), value=claims)
        else:
            b.unusable("too_many_items", quote)
    if claims:
        brief["claims"] = claims

    photos_status, photos_quote, photos_span = b.verified(
        mapping.useStorePhotos.status, mapping.useStorePhotos.quote
    )
    if photos_status in ("said", "inferred"):
        brief["useStorePhotos"] = bool(mapping.useStorePhotos.value)
        b.state(
            "useStorePhotos",
            photos_status,
            mapping.useStorePhotos.confidence,
            photos_quote,
            photos_span,
            value=str(brief["useStorePhotos"]).lower(),
        )
    else:
        brief["useStorePhotos"] = False
        b.state("useStorePhotos", "from_settings", 1.0)

    en_status, en_quote, en_span = b.verified(mapping.englishCopy.status, mapping.englishCopy.quote)
    if en_status in ("said", "inferred") and mapping.englishCopy.value:
        brief["languages"] = ["id", "en"]
        b.state(
            "languages",
            en_status,
            mapping.englishCopy.confidence,
            en_quote,
            en_span,
            value="id, en",
        )
    else:
        brief["languages"] = ["id"]
        b.state("languages", "from_settings", 1.0)

    halal_status, halal_quote, halal_span = b.verified(
        mapping.halalMarkRequested.status, mapping.halalMarkRequested.quote
    )
    brief["showHalalMark"] = False
    if halal_status in ("said", "inferred") and mapping.halalMarkRequested.value:
        if product is not None and product.get("halalDisplayAllowed"):
            brief["showHalalMark"] = True
            b.state(
                "showHalalMark",
                halal_status,
                mapping.halalMarkRequested.confidence,
                halal_quote,
                halal_span,
                value="true",
            )
        else:
            b.unusable("halal_without_certificate", halal_quote)
            b.state("showHalalMark", "not_supported", 0.0, halal_quote)
    else:
        b.state("showHalalMark", "from_settings", 1.0)

    reg = mapping.registrationRequested
    reg_status, reg_quote, reg_span = b.verified(reg.status, reg.quote)
    brief["showRegistration"] = "none"
    if reg_status in ("said", "inferred") and reg.value not in ("", "none"):
        if product is not None and reg.value in (product.get("registrations") or []):
            brief["showRegistration"] = reg.value
            b.state(
                "showRegistration", reg_status, reg.confidence, reg_quote, reg_span, value=reg.value
            )
        else:
            b.unusable("registration_not_on_file", reg_quote)
            b.state("showRegistration", "not_supported", 0.0, reg_quote)
    else:
        b.state("showRegistration", "from_settings", 1.0)

    brief["presetId"] = defaults.preset_id or "auto"
    b.state("presetId", "from_settings", 1.0)
    if defaults.image_engine:
        brief["imageEngine"] = defaults.image_engine
    b.state("imageEngine", "from_settings", 1.0)

    for item in mapping.notUsable:
        if quote_span(b.transcript, item.quote) is not None or not item.quote:
            b.unusable(item.kind, item.quote)

    highlights.apply_suggestions(b.states, b.values, touched or {})
    return Normalized(
        proposed_brief=brief,
        field_states=b.states,
        product_candidates=candidates,
        not_usable=b.not_usable,
        values=b.values,
    )
