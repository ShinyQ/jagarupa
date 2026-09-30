"""Safety screen (T029, research R5, constitution V): Content Safety on the working copy before
any other model call. Max severity 0 pass, 2..3 `needs_review`, 4 or above `quarantined`.
Failures retry 3 times, then the asset fails closed (`safety_unavailable`)."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from app.library.models import Models
from app.library.pipeline.normalize import encode_jpeg, resized
from app.library.pipeline.state import AssetFailed, AssetWork, Sleep
from app.library.ports import SafetyResult

if TYPE_CHECKING:
    from app.library.ports import LibraryDeps
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

RETRIES = 3
BACKOFF_SECONDS = (0.5, 1.0, 2.0)
REVIEW_MIN = 2
QUARANTINE_MIN = 4
SAFETY_LONG_EDGE = 2048


def safety_status(max_severity: int) -> str:
    if max_severity >= QUARANTINE_MIN:
        return "quarantined"
    if max_severity >= REVIEW_MIN:
        return "needs_review"
    return "pass"


async def _analyze(deps: LibraryDeps, image: bytes, sleep: Sleep, work: AssetWork) -> SafetyResult:
    for attempt in range(RETRIES + 1):
        try:
            work.usage.safetyCalls += 1
            return await deps.ai.safety.analyze(image)
        except Exception as exc:  # noqa: BLE001 - any failure is retried, then fails closed
            if attempt == RETRIES:
                raise AssetFailed("safety_unavailable", "safety") from exc
            logger.warning("safety retry %d: %s", attempt + 1, type(exc).__name__)
            await sleep(BACKOFF_SECONDS[min(attempt, len(BACKOFF_SECONDS) - 1)])
    raise AssertionError("unreachable")


async def screen(deps: LibraryDeps, ctx: TenantContext, work: AssetWork, sleep: Sleep) -> str:
    """Returns the safety status; quarantine writes the audit entry and stops the asset."""
    assert work.image is not None
    payload = encode_jpeg(resized(work.image, SAFETY_LONG_EDGE), 85)
    result = await _analyze(deps, payload, sleep, work)
    asset = work.asset
    status = safety_status(result.max_severity)
    if status == "needs_review" and asset.safety.confirmedBy:
        status = "pass"
    asset.safety.status = status  # type: ignore[assignment]
    asset.safety.maxSeverity = result.max_severity
    asset.safety.categories = [c for c in result.categories if c in _CATEGORIES]  # type: ignore[misc]
    asset.models = asset.models or Models()
    asset.models.safetyApiVersion = getattr(deps.ai.safety, "api_version", None)
    if status == "quarantined":
        asset.status = "quarantined"
        work.reason_code = "safety_quarantined"
        work.image = None
        await deps.audit.record(
            ctx,
            "library.asset_quarantined",
            asset.id,
            after={"maxSeverity": result.max_severity, "categories": asset.safety.categories},
        )
    return status


_CATEGORIES = ("Hate", "SelfHarm", "Sexual", "Violence")
