"""Content Safety per composed asset (T027, FR-037, research R14): one image analysis on a copy
within service limits, one retry; on failure the result is omitted so the final gate fails
closed."""

from __future__ import annotations

import io
import logging
from typing import Any

from PIL import Image

from app.core.ids import iso

logger = logging.getLogger(__name__)


def _within_limits(data: bytes, max_edge: int, max_bytes: int) -> bytes:
    with Image.open(io.BytesIO(data)) as im:
        if max(im.size) <= max_edge and len(data) <= max_bytes:
            return data
        copy = im.convert("RGB")
        copy.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        copy.save(buf, "JPEG", quality=85)
        return buf.getvalue()


async def analyze(port: Any, data: bytes, cfg: dict[str, Any]) -> dict[str, Any] | None:
    if port is None:
        return None
    payload = _within_limits(
        data, int(cfg["contentSafety"]["maxEdgePx"]), int(cfg["safetyMaxBytes"])
    )
    for attempt in range(1 + int(cfg["contentSafety"]["retries"])):
        try:
            result = await port.analyze(payload)
        except Exception as exc:  # noqa: BLE001 - one retry, then omit (007 fails closed)
            logger.warning(
                "composer content safety attempt %d failed: %s", attempt + 1, type(exc).__name__
            )
            continue
        severities = dict(getattr(result, "severities", {}) or {})
        worst = int(getattr(result, "max_severity", 0) or 0)
        return {
            "worstSeverity": min((0, 2, 4, 6), key=lambda s: abs(s - worst)) if worst else 0,
            "categories": {k: int(v) for k, v in severities.items()},
            "analyzedAt": iso(),
        }
    return None
