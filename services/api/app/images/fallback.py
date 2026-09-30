"""Consented fallback (FR-039 to FR-042, research R8): the next engine along
`IMAGE_MODEL_FALLBACK_ORDER` after the current one that is allowed for the tenant, selectable
(offered, available, not preview-gated, not parity-hidden), supports the operation's needs and
whose credits for the remaining work fit the remaining reservation. Switches are sticky."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from app.images.capabilities import ImageOp
from app.images.catalog import ImageCatalog

Reason = Literal["throttled", "unavailable", "capacity_zero"]


@dataclass(frozen=True)
class Switch:
    from_engine: str
    to_engine: str
    reason: Reason


def supports(catalog: ImageCatalog, engine_id: str, op: ImageOp) -> bool:
    caps = catalog.capabilities(engine_id)
    if op.operation == "edit" and not caps.edit:
        return False
    if op.operation == "generate" and not caps.generate:
        return False
    if op.mask is not None and not op.mask_optional and not caps.mask:
        return False
    return not (op.references and op.operation == "edit" and caps.max_reference_images < 1)


def next_engine(
    catalog: ImageCatalog,
    current: str,
    allowed: list[str],
    op: ImageOp,
    fits: Callable[[str], bool],
    tried: set[str] | None = None,
) -> str | None:
    """`fits(engine_id) -> bool` checks the remaining-plan credits against the reservation."""
    order = catalog.fallback_order
    start = order.index(current) + 1 if current in order else 0
    tried = tried or set()
    for engine_id in order[start:]:
        if engine_id == current or engine_id in tried:
            continue
        if engine_id not in allowed or not catalog.selectable(engine_id):
            continue
        if not supports(catalog, engine_id, op) or not fits(engine_id):
            continue
        return engine_id
    return None


def eligible(platform_switch: bool, run_consent: bool) -> bool:
    return platform_switch and run_consent
