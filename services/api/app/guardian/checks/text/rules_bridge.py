"""Text phase bridge to the rules hook (T032, T047, FR-010, FR-045).

The Guardian never holds rule wording: text visible in the image (in-loop) or the approved copy
(final) goes to the 006 `RulesHook.copy_checks` (008 packs when installed, the 006 default until
then) and its findings are mapped with their own rule ids and message keys. Channel gates (CH-xxx)
use `RulesHook.channel_checks` when 008 provides it; otherwise they stay `not_evaluated`.
Pack vision rules (`RulesHook.vision_rules`, 008 copy-rules.v1 `visionRule`) are fetched for the
stage and added to the first-pass and final-judge catalogs; a hook without the method or a
failing call adds none (the pack's code evaluators still decide their gates).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Any

from app.campaign import hooks
from app.campaign.models import MESSAGE_KEY_PATTERN, RULE_ID_PATTERN, Finding

logger = logging.getLogger(__name__)

VISION_FIXES = frozenset({"post", "regenerate", "rewrite", "none"})
SEVERITIES = frozenset({"BLOCKER", "MAJOR", "MINOR"})
_RULE_ID = re.compile(RULE_ID_PATTERN)
_MESSAGE_KEY = re.compile(MESSAGE_KEY_PATTERN)


@dataclass
class RulesOutcome:
    ran: bool = False
    channel_ran: bool = False
    findings: list[Finding] = field(default_factory=list)
    disclaimers: list[dict[str, str]] = field(default_factory=list)
    # 008 "Panduan JagaRupa" citations per rule id (rule-finding.v1 `playbookCitations`).
    citations: dict[str, list[dict[str, Any]]] = field(default_factory=dict)


def as_copy(texts: dict[str, str]) -> dict[str, Any]:
    """Copy-pack shaped dict the rules hook accepts (`languages.id.{headline,caption,cta}`)."""
    return {
        "languages": {
            "id": {
                "headline": texts.get("headline", ""),
                "caption": texts.get("caption", ""),
                "cta": texts.get("cta", ""),
                "hashtags": [],
            }
        }
    }


CITATION_KEYS = ("refId", "sourceFile", "section", "ruleIds", "excerpt", "playbookVersion")


def playbook_citations(rule_findings: list[Any]) -> dict[str, list[dict[str, Any]]]:
    """Citations of the rules hook's full findings by rule id (first three per rule); the
    verdict Finding shape has no room for them, so the report joins them back by rule id."""
    out: dict[str, list[dict[str, Any]]] = {}
    for item in rule_findings or []:
        if not isinstance(item, dict):
            continue
        rule_id = str(item.get("ruleId") or "")
        cites = [
            {k: c.get(k) for k in CITATION_KEYS}
            for c in item.get("playbookCitations") or []
            if isinstance(c, dict) and all(k in c for k in CITATION_KEYS)
        ]
        if rule_id and cites and rule_id not in out:
            out[rule_id] = cites[:3]
    return out


CHANNEL_FIX = {"post": "post", "regenerate": "regenerate", "input": "none", "none": "none"}
CHANNEL_AGENT = {"composer": "composer", "art_director": "art_director"}


def _mapped(finding: Any, channel: bool = False) -> Finding:
    data = finding.model_dump(exclude_none=True) if hasattr(finding, "model_dump") else finding
    data = dict(data)
    if channel:
        # 009 `channel-check.v1` results: routes `input` and agent `user` mean the seller acts.
        data["fix"] = CHANNEL_FIX.get(str(data.get("fix") or "post"), "none")
        data["targetAgent"] = CHANNEL_AGENT.get(str(data.get("targetAgent") or ""), "none")
        if data["fix"] == "post" and data["targetAgent"] == "none":
            data["targetAgent"] = "composer"
    data = {k: v for k, v in data.items() if k in Finding.model_fields}
    data.setdefault("fix", "rewrite")
    data.setdefault("targetAgent", "copywriter")
    data["method"] = "code" if channel else "text"
    data["gate"] = "channel" if channel else "brand"
    return Finding.model_validate(data)


def channel_failures(results: list[Any]) -> list[Finding]:
    """Failed channel checks as findings; `pass`, `not_applicable`, `delegated` are not findings
    and `not_evaluated` stays visible to the gate as no finding (the CH gate then passes only if
    every check ran)."""
    out: list[Finding] = []
    for item in results or []:
        data = item.model_dump(exclude_none=True) if hasattr(item, "model_dump") else dict(item)
        if data.get("status", "fail") != "fail":
            continue
        try:
            out.append(_mapped(data, channel=True))
        except Exception:  # noqa: BLE001 - a malformed result is dropped, never a pass
            logger.warning("guardian: channel check result dropped")
    return out


async def run_rules(
    ctx: Any,
    texts: dict[str, str],
    brand: Any,
    *,
    brief: Any = None,
    channel_asset: dict[str, Any] | None = None,
    ocr: list[dict[str, Any]] | None = None,
) -> RulesOutcome:
    out = RulesOutcome()
    rules = hooks.get("rules")
    if any(v.strip() for v in texts.values()):
        try:
            result = await rules.copy_checks(ctx, as_copy(texts), brief, brand)
        except Exception:  # noqa: BLE001 - reported as not evaluated, never a pass
            logger.warning("rules hook copy_checks failed in guardian text phase")
        else:
            out.ran = True
            out.findings.extend(_mapped(f) for f in result.findings or [])
            out.disclaimers = list(result.disclaimers or [])
            out.citations = playbook_citations(getattr(result, "rule_findings", None) or [])
    else:
        out.ran = True
    channel_checks = getattr(rules, "channel_checks", None)
    if channel_asset is not None and channel_checks is not None:
        try:
            try:
                results = await channel_checks(ctx, channel_asset, brand, ocr=ocr)
            except TypeError:
                results = await channel_checks(ctx, channel_asset, brand)
        except Exception:  # noqa: BLE001 - CH gates stay not_evaluated
            logger.warning("rules hook channel_checks failed in guardian final gate")
        else:
            out.channel_ran = True
            out.findings.extend(channel_failures(results))
    return out


async def pack_vision_rules(ctx: Any, brand: Any, brief: Any, stage: str) -> list[dict[str, Any]]:
    """Pack vision rules for `stage` (`ruleId`, `severity`, `instruction`, `fix`, `messageKey`,
    `verified`); malformed items are dropped, a missing or failing hook method yields none."""
    vision_rules = getattr(hooks.get("rules"), "vision_rules", None)
    if vision_rules is None:
        return []
    try:
        items = await vision_rules(ctx, brand, brief, stage)
    except Exception:  # noqa: BLE001 - the judge then runs without pack vision rules
        logger.warning("rules hook vision_rules failed in guardian vision phase")
        return []
    out: dict[str, dict[str, Any]] = {}
    for item in items or []:
        if not isinstance(item, dict):
            continue
        rule_id = str(item.get("ruleId") or "")
        instruction = str(item.get("instruction") or "").strip()
        if not _RULE_ID.match(rule_id) or not instruction or rule_id in out:
            continue
        if stage not in (item.get("stages") or [stage]):
            continue
        key = str(item.get("messageKey") or "")
        out[rule_id] = {
            "ruleId": rule_id,
            "severity": item.get("severity") if item.get("severity") in SEVERITIES else "MAJOR",
            "instruction": instruction[:600],
            "fix": item.get("fix") if item.get("fix") in VISION_FIXES else "none",
            "messageKey": key if _MESSAGE_KEY.match(key) else None,
            "verified": item.get("verified") if isinstance(item.get("verified"), bool) else None,
        }
    return list(out.values())
