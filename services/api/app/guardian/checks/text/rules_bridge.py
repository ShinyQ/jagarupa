"""Text phase bridge to the rules hook (T032, T047, FR-010, FR-045).

The Guardian never holds rule wording: text visible in the image (in-loop) or the approved copy
(final) goes to the 006 `RulesHook.copy_checks` (008 packs when installed, the 006 default until
then) and its findings are mapped with their own rule ids and message keys. Channel gates (CH-xxx)
use `RulesHook.channel_checks` when 008 provides it; otherwise they stay `not_evaluated`.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from app.campaign import hooks
from app.campaign.models import Finding

logger = logging.getLogger(__name__)


@dataclass
class RulesOutcome:
    ran: bool = False
    channel_ran: bool = False
    findings: list[Finding] = field(default_factory=list)
    disclaimers: list[dict[str, str]] = field(default_factory=list)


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


def _mapped(finding: Any, channel: bool = False) -> Finding:
    data = finding.model_dump(exclude_none=True) if hasattr(finding, "model_dump") else finding
    data = {k: v for k, v in dict(data).items() if k in Finding.model_fields}
    data.setdefault("fix", "rewrite")
    data.setdefault("targetAgent", "copywriter")
    data["method"] = "text"
    data["gate"] = "channel" if channel else "brand"
    return Finding.model_validate(data)


async def run_rules(
    ctx: Any,
    texts: dict[str, str],
    brand: Any,
    *,
    brief: Any = None,
    channel_asset: dict[str, Any] | None = None,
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
    else:
        out.ran = True
    channel_checks = getattr(rules, "channel_checks", None)
    if channel_asset is not None and channel_checks is not None:
        try:
            findings = await channel_checks(ctx, channel_asset, brand)
        except Exception:  # noqa: BLE001 - CH gates stay not_evaluated
            logger.warning("rules hook channel_checks failed in guardian final gate")
        else:
            out.channel_ran = True
            out.findings.extend(_mapped(f, channel=True) for f in findings or [])
    return out
