"""Default rules hook (FR-010, FR-054, FR-055) until 008 installs rules packs.

`precheck` scans the claim and promo fields with the seed claim rules
(`config/campaign_rules_seed.yaml`: cure claims, fake returns, fake halal as BLOCKER), the brand
rubric banned groups (except the copy-level `slop` group) and, when Content Safety is configured,
the `jr-brand-banned` blocklist. `copy_checks` returns the banned phrase lists for the Copywriter
(seed `banned_phrases_copy.yaml` plus brand banned terms) and BLOCKER findings found in the copy.
"""

from __future__ import annotations

import hashlib
import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

import yaml

from app.campaign.hooks.base import BrandContext, CopyRules, RulesResolution, ScanResult
from app.campaign.hooks.channel_provider import get_channel_pack_provider
from app.campaign.models import CampaignBrief, Finding, PrecheckFinding

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

SEED_PATH = Path(__file__).resolve().parents[3] / "config" / "campaign_rules_seed.yaml"
BRAND_BLOCKLIST = "jr-brand-banned"
COPY_LEVEL_GROUPS = frozenset({"slop"})
VALID_HALAL = frozenset({"valid", "expiring"})


@lru_cache
def seed_rules() -> dict[str, Any]:
    with SEED_PATH.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data.get("rules"), list):
        raise ValueError("campaign_rules_seed.yaml: missing rules")
    return data


@lru_cache(maxsize=512)
def _pattern(term: str) -> re.Pattern[str]:
    return re.compile(r"(?<!\w)" + re.escape(term.lower()) + r"(?!\w)")


def matches(text: str, term: str) -> bool:
    return bool(term.strip()) and _pattern(term.strip()).search(text.lower()) is not None


SEED_PACK_ID = "seed/campaign-rules"


def find_spans(text: str, term: str) -> list[tuple[int, int]]:
    """Character spans of `term` in `text` (case-insensitive, word boundaries)."""
    if not term.strip():
        return []
    return [(m.start(), m.end()) for m in _pattern(term.strip()).finditer(text.lower())]


def text_finding(
    *,
    rule_id: str,
    severity: str,
    message_key: str,
    text: str,
    span: tuple[int, int],
    pack_id: str,
    pack_version: int,
    params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """One `rule-finding.v1` dict for a transcript match (field `transcript`)."""
    start, end = span
    quote = text[start:end]
    fingerprint = hashlib.sha256(f"{rule_id}|{start}|{end}|{quote.lower()}".encode()).hexdigest()
    return {
        "ruleId": rule_id,
        "severity": severity,
        "ruleSeverity": severity,
        "field": "transcript",
        "messageKey": message_key,
        "params": {"term": quote, **(params or {})},
        "checkType": "text",
        "detector": "deterministic",
        "evidence": {"quote": quote, "start": start, "end": end},
        "fixHintKey": message_key,
        "fix": "input",
        "target": "user",
        "sourceCitations": [],
        "packId": pack_id,
        "packVersion": pack_version,
        "verified": False,
        "confirmable": severity == "MAJOR",
        "fingerprint": fingerprint[:16],
    }
@lru_cache(maxsize=256)
def _regex(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


def rule_hit(text: str, rule: dict[str, Any]) -> bool:
    """Term (word boundary) or regex pattern match of one seed rule on one text."""
    terms = [*rule["terms"].get("id", []), *rule["terms"].get("en", [])]
    if any(matches(text, t) for t in terms):
        return True
    return any(_regex(p).search(text) for p in rule.get("patterns") or [])


_STATED_DISCOUNT = re.compile(r"(?:diskon|potongan|discount|off|hemat)\s*(\d{1,3})\s*%", re.I)
_STATED_DISCOUNT_AFTER = re.compile(r"(\d{1,3})\s*%\s*(?:off|diskon)", re.I)
DISCOUNT_TOLERANCE_POINTS = 2


def discount_inconsistent(brief: CampaignBrief, fields: dict[str, str]) -> str | None:
    """Field whose stated discount exceeds the discount the brief's own prices give (016 FR-003)."""
    promo = brief.promo
    normal = promo.normalPriceIdr if promo else None
    price = promo.promoPriceIdr if promo else None
    if not normal or price is None or price >= normal:
        return None
    real = (normal - price) * 100 / normal
    stated: list[tuple[str, int]] = []
    if promo and promo.percent:
        stated.append(("promo", int(promo.percent)))
    for path, text in fields.items():
        for rx in (_STATED_DISCOUNT, _STATED_DISCOUNT_AFTER):
            stated.extend((_base_field(path), int(m.group(1))) for m in rx.finditer(text))
    for field_name, pct in stated:
        if pct > real + DISCOUNT_TOLERANCE_POINTS:
            return field_name
    return None


def group_rule_id(group: str) -> str:
    slug = re.sub(r"[^A-Z0-9]", "", group.upper())[:10] or "TERM"
    return f"BAN-{slug}"


def brief_fields(brief: CampaignBrief) -> dict[str, str]:
    """User-provided claim and promo text by field path (never logged or emitted)."""
    fields: dict[str, str] = {}
    for name in ("claims", "facts"):
        for i, value in enumerate(getattr(brief, name) or []):
            fields[f"{name}.{i}"] = value
    if brief.keyMessage:
        fields["keyMessage"] = brief.keyMessage
    if brief.promo and brief.promo.headline:
        fields["promo.headline"] = brief.promo.headline
    return fields


def _base_field(path: str) -> str:
    return path.split(".")[0] if path.startswith(("claims", "facts")) else path


class DefaultRules:
    def __init__(
        self,
        content_safety: Any = None,
        blocklists: list[str] | None = None,
        seed: dict[str, Any] | None = None,
    ) -> None:
        self.content_safety = content_safety
        self.blocklists = [b for b in (blocklists or []) if b == BRAND_BLOCKLIST]
        # Seed override for the offline must-refuse gate tests (016); None = the config file.
        self._seed = seed

    @property
    def seed(self) -> dict[str, Any]:
        return self._seed if self._seed is not None else seed_rules()

    def _scan(
        self,
        fields: dict[str, str],
        brand: BrandContext | None,
        halal_valid: bool,
        brief: CampaignBrief | None = None,
    ) -> list[PrecheckFinding]:
        found: dict[tuple[str, str], PrecheckFinding] = {}
        seed = self.seed
        allowed = set(seed.get("fields") or [])
        for rule in seed["rules"]:
            if rule.get("check") != "discount_consistency" or brief is None:
                continue
            field_name = discount_inconsistent(brief, fields)
            if field_name is not None:
                found[(rule["ruleId"], field_name)] = PrecheckFinding(
                    ruleId=rule["ruleId"],
                    severity=rule["severity"],
                    field=field_name,
                    messageKey=rule["messageKey"],
                    verified=False,
                )
        for path, text in fields.items():
            if _base_field(path) not in allowed:
                continue
            for rule in seed["rules"]:
                if rule.get("when") == "halal_not_valid" and halal_valid:
                    continue
                if rule_hit(text, rule):
                    key = (rule["ruleId"], _base_field(path))
                    found.setdefault(
                        key,
                        PrecheckFinding(
                            ruleId=rule["ruleId"],
                            severity=rule["severity"],
                            field=_base_field(path),
                            messageKey=rule["messageKey"],
                            verified=False,
                        ),
                    )
            for group, spec in ((brand.banned_groups if brand else {}) or {}).items():
                if group in COPY_LEVEL_GROUPS:
                    continue
                terms = [*(spec.get("id") or []), *(spec.get("en") or [])]
                if any(matches(text, t) for t in terms):
                    rule_id = group_rule_id(group)
                    found.setdefault(
                        (rule_id, _base_field(path)),
                        PrecheckFinding(
                            ruleId=rule_id,
                            severity=spec.get("severity", "MAJOR"),
                            field=_base_field(path),
                            messageKey="findings.banned_term",
                            params={"group": group},
                            verified=False,
                        ),
                    )
        return list(found.values())

    async def _blocklist(self, fields: dict[str, str]) -> list[PrecheckFinding]:
        if self.content_safety is None or not self.blocklists or not fields:
            return []
        out: list[PrecheckFinding] = []
        for field_name in dict.fromkeys(_base_field(p) for p in fields):
            text = "\n".join(v for p, v in fields.items() if _base_field(p) == field_name)
            try:
                result = await self.content_safety.analyze_text(text, self.blocklists)
            except Exception as exc:  # noqa: BLE001 - G1 checks the same blocklist fail-closed
                logger.warning("rules precheck blocklist call failed: %s", type(exc).__name__)
                return out
            if getattr(result, "blocklist_hit", False):
                out.append(
                    PrecheckFinding(
                        ruleId="BAN-BRAND-01",
                        severity="BLOCKER",
                        field=field_name,
                        messageKey="findings.BAN-BRAND-01",
                        verified=False,
                    )
                )
        return out

    async def precheck(
        self, ctx: TenantContext, brief: CampaignBrief, brand: BrandContext | None
    ) -> list[PrecheckFinding]:
        del ctx  # tenant scope is carried by the brand snapshot and the brief
        halal = ((brand.product if brand else {}) or {}).get("halal") or {}
        fields = brief_fields(brief)
        findings = self._scan(fields, brand, halal.get("status") in VALID_HALAL, brief)
        findings.extend(await self._blocklist(fields))
        return findings

    async def scan_text(
        self,
        ctx: TenantContext,
        text: str,
        brand: BrandContext | None,
        product_category: str | None,
    ) -> ScanResult:
        """Seed claim rules and brand banned groups over free text, with offsets."""
        del ctx, product_category
        seed = seed_rules()
        halal_valid = ((brand.product if brand else {}) or {}).get("halal", {}).get(
            "status"
        ) in VALID_HALAL
        version = int(seed.get("version") or 1)
        findings: list[dict[str, Any]] = []
        seen: set[tuple[str, int, int]] = set()

        def add(rule_id: str, severity: str, key: str, span: tuple[int, int], **extra: Any) -> None:
            if (rule_id, *span) in seen:
                return
            seen.add((rule_id, *span))
            findings.append(
                text_finding(
                    rule_id=rule_id,
                    severity=severity,
                    message_key=key,
                    text=text,
                    span=span,
                    pack_id=SEED_PACK_ID,
                    pack_version=version,
                    params=extra or None,
                )
            )

        for rule in seed["rules"]:
            if rule.get("when") == "halal_not_valid" and halal_valid:
                continue
            for term in [*rule["terms"].get("id", []), *rule["terms"].get("en", [])]:
                for span in find_spans(text, term):
                    add(rule["ruleId"], rule["severity"], rule["messageKey"], span)
        for group, spec in ((brand.banned_groups if brand else {}) or {}).items():
            if group in COPY_LEVEL_GROUPS:
                continue
            for term in [*(spec.get("id") or []), *(spec.get("en") or [])]:
                for span in find_spans(text, term):
                    add(
                        group_rule_id(group),
                        spec.get("severity", "MAJOR"),
                        "findings.banned_term",
                        span,
                        group=group,
                    )
        findings.sort(key=lambda f: (f["evidence"]["start"], f["ruleId"]))
        # Overlapping matches of one rule (for example "menyembuhkan" inside "menyembuhkan
        # kanker") keep the longest span only.
        kept: list[dict[str, Any]] = []
        for finding in findings:
            ev = finding["evidence"]
            overlap = next(
                (
                    k
                    for k in kept
                    if k["ruleId"] == finding["ruleId"]
                    and k["evidence"]["start"] < ev["end"]
                    and ev["start"] < k["evidence"]["end"]
                ),
                None,
            )
            if overlap is None:
                kept.append(finding)
            elif ev["end"] - ev["start"] > (
                overlap["evidence"]["end"] - overlap["evidence"]["start"]
            ):
                kept[kept.index(overlap)] = finding
        packs = [{"packId": SEED_PACK_ID, "version": version}]
        digest = hashlib.sha256(
            "|".join(f["fingerprint"] for f in kept).encode() + SEED_PACK_ID.encode()
        ).hexdigest()[:16]
        return ScanResult(findings=kept[:20], pack_versions=packs, fingerprint=digest)

    async def copy_checks(
        self, ctx: TenantContext, copy: Any, brief: Any, brand: BrandContext
    ) -> CopyRules:
        from app.campaign.config import banned_phrases_copy

        del ctx, brief
        seed = banned_phrases_copy()
        banned = {
            "id": list(dict.fromkeys([*seed.get("id", []), *brand.banned_terms])),
            "en": list(dict.fromkeys([*seed.get("en", []), *brand.banned_terms])),
        }
        texts = _copy_texts(copy)
        findings: list[Finding] = []
        halal_valid = ((brand.product or {}).get("halal") or {}).get("status") in VALID_HALAL
        seen: set[str] = set()
        for rule in self.seed["rules"]:
            if rule.get("when") == "halal_not_valid" and halal_valid:
                continue
            hit = any(rule_hit(t, rule) for t in texts)
            if hit and rule["ruleId"] not in seen:
                seen.add(rule["ruleId"])
                findings.append(
                    Finding(
                        ruleId=rule["ruleId"],
                        severity=rule["severity"],
                        fix="rewrite",
                        targetAgent="copywriter",
                        messageKey=rule["messageKey"],
                        verified=False,
                    )
                )
        return CopyRules(disclaimers=[], banned=banned, findings=findings)

    # 008 additive methods: safe defaults until the rules packs hook is registered.

    async def resolve(self, ctx: TenantContext, brand: Any, brief: Any, at: Any = None) -> Any:
        del ctx, brand, brief, at
        return RulesResolution(fingerprint=seed_fingerprint())

    async def text_checks(
        self, ctx: TenantContext, texts: dict[str, str], brief: Any, brand: Any, stage: str
    ) -> CopyRules:
        del ctx, texts, brief, brand
        return CopyRules(stage=stage)

    async def vision_rules(self, ctx: TenantContext, brand: Any, brief: Any, stage: str) -> list:
        del ctx, brand, brief, stage
        return []

    async def generation_constraints(self, ctx: TenantContext, brand: Any, brief: Any) -> list:
        del ctx, brand, brief
        return []

    async def channel_checks(
        self,
        ctx: TenantContext,
        composed: dict[str, Any],
        brand: BrandContext | None,
        ocr: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        """Channel checks through the 009 provider slot; empty while no provider is installed."""
        provider = get_channel_pack_provider()
        if provider is None:
            return []
        return await provider.channel_checks(ctx, composed, brand, ocr=ocr)


@lru_cache
def seed_fingerprint() -> str:
    return hashlib.sha256(SEED_PATH.read_bytes()).hexdigest()[:16]


def _copy_texts(copy: Any) -> list[str]:
    if copy is None:
        return []
    data = copy.model_dump(by_alias=True) if hasattr(copy, "model_dump") else dict(copy)
    out: list[str] = []
    for variant in (data.get("languages") or {}).values():
        for key in ("headline", "caption", "cta"):
            if variant.get(key):
                out.append(str(variant[key]))
        out.extend(str(h) for h in variant.get("hashtags") or [])
    return out
