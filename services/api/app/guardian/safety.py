"""Content Safety mapping for REG-SAFE-01 (T034, T050, FR-040 to FR-042, research R11).

Worst image severity: 0 no finding; 2 a MAJOR finding with fix `none` and `needsReview` (verdict
cannot pass); 4 or above a BLOCKER (verdict `fail`). In-loop the 005 generation result is used
(every non built-in-filter engine output is screened by 005; built-in filter engines rely on the
Azure OpenAI filter); at the final stage the composed-asset result is used or the asset is analyzed
here (JPEG copy, one retry). Unavailability fails closed with evidence `IMAGE_SAFETY_UNAVAILABLE`.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any

from app.campaign.models import Finding, SafetyInfo
from app.guardian.clients.vision_read import downscale_jpeg

logger = logging.getLogger(__name__)

RULE = "REG-SAFE-01"
RETRY_S = 0.8


@dataclass
class SafetyOutcome:
    info: SafetyInfo | None
    finding: Finding | None
    status: str  # "pass" | "fail" (gate check status)


def _bucket(severity: int) -> int:
    if severity >= 6:
        return 6
    if severity >= 4:
        return 4
    if severity >= 2:
        return 2
    return 0


def map_severity(
    worst: int, source: str, categories: dict[str, int] | None = None
) -> SafetyOutcome:
    level = _bucket(int(worst))
    cats = {k: _bucket(v) for k, v in (categories or {}).items() if _bucket(v) > 0} or None
    info = SafetyInfo(worstSeverity=level, source=source, categories=cats)  # type: ignore[arg-type]
    if level == 0:
        return SafetyOutcome(info, None, "pass")
    if level == 2:
        return SafetyOutcome(
            info,
            Finding(
                ruleId=RULE,
                checkId=RULE,
                severity="MAJOR",
                fix="none",
                targetAgent="none",
                messageKey=f"guardian.rules.{RULE}.review",
                params={"severity": level},
                gate="safety",
                method="code",
                needsReview=True,
            ),
            "pass",
        )
    return SafetyOutcome(
        info,
        Finding(
            ruleId=RULE,
            checkId=RULE,
            severity="BLOCKER",
            fix="none",
            targetAgent="none",
            messageKey=f"guardian.rules.{RULE}.block",
            params={"severity": level},
            gate="safety",
            method="code",
        ),
        "fail",
    )


def unavailable() -> SafetyOutcome:
    return SafetyOutcome(
        None,
        Finding(
            ruleId=RULE,
            checkId=RULE,
            severity="BLOCKER",
            fix="none",
            targetAgent="none",
            messageKey=f"guardian.rules.{RULE}.block",
            evidence="IMAGE_SAFETY_UNAVAILABLE",
            gate="safety",
            method="code",
        ),
        "fail",
    )


def from_candidate(safety: str | None) -> SafetyOutcome:
    """In-loop: the 006 candidate carries the 005 decision (`pass` screened or built-in filter,
    `needs_review` severity 2); blocked candidates never reach the Guardian."""
    if safety == "needs_review":
        return map_severity(2, "generation")
    if safety == "blocked":
        return map_severity(4, "generation")
    return map_severity(0, "generation")


async def analyze(screen: Any, image: bytes, source: str = "guardian") -> SafetyOutcome:
    """Analyze a JPEG copy (Content Safety image limit); one retry, then fail closed."""
    if screen is None:
        return unavailable()
    jpeg = downscale_jpeg(image, max_edge=2048)
    for attempt in range(2):
        try:
            result = await screen.analyze(jpeg)
            return map_severity(result.max_severity, source, dict(result.severities or {}))
        except Exception as exc:  # noqa: BLE001 - fail closed after one retry
            logger.warning("guardian safety analysis failed: %s", type(exc).__name__)
            if attempt == 0:
                await asyncio.sleep(RETRY_S)
    return unavailable()


async def from_composed(screen: Any, composed_safety: Any, image: bytes) -> SafetyOutcome:
    if composed_safety is not None:
        return map_severity(
            composed_safety.worstSeverity, "composer", dict(composed_safety.categories or {})
        )
    return await analyze(screen, image)
