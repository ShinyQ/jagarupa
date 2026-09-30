"""Eval tile (T051, research R10, R11, FR-032 to FR-035).

Reads `eval_summary` docs (016) from `tenants` partition `_platform`: latest 5 by `completedAt`,
`failed` never shown, each validated with the reader model (any `1.x`, unknown properties
ignored); invalid docs and other majors are skipped with a warning span. Targets come from
`health_metrics.yaml`; the web marks "belum signifikan" when `abTest.ciLow` is below 0.5.
Tenant callers never get `reportUrl`, and no view carries `tenantId`.
"""

from __future__ import annotations

import logging
from typing import Any

from pydantic import ValidationError

from app.health.models import EvalHistoryPoint, EvalSummary, EvalTargets, EvalTile
from app.health.telemetry import health_span

logger = logging.getLogger(__name__)
HISTORY = 5
SHOWN = frozenset({"complete", "partial"})


def valid_summaries(docs: list[dict[str, Any]]) -> list[EvalSummary]:
    out: list[EvalSummary] = []
    for doc in docs:
        try:
            summary = EvalSummary.model_validate(doc)
        except ValidationError:
            with health_span("eval.skipped", None, reason_code="invalid"):
                logger.warning("eval summary %s skipped: invalid or other major", doc.get("id"))
            continue
        if summary.status in SHOWN:
            out.append(summary)
    out.sort(key=lambda s: s.completedAt, reverse=True)
    return out


def _view(doc: dict[str, Any], *, operator: bool) -> dict[str, Any]:
    body = {k: v for k, v in doc.items() if not k.startswith("_")}
    body.pop("tenantId", None)
    body.pop("type", None)
    if not operator:
        body["reportUrl"] = None
    return body


def eval_tile(docs: list[dict[str, Any]], targets: dict[str, Any], *, operator: bool) -> EvalTile:
    by_id = {str(d.get("id")): d for d in docs}
    summaries = valid_summaries(docs)[:HISTORY]
    latest = summaries[0] if summaries else None
    history = [
        EvalHistoryPoint(
            datasetVersion=s.datasetVersion,
            completedAt=s.completedAt,
            firstPass=s.metrics.firstPass,
            final=s.metrics.final,
        )
        for s in reversed(summaries)
    ]
    return EvalTile(
        latest=_view(by_id[latest.id], operator=operator) if latest else None,
        latestPartial=bool(latest and latest.status == "partial"),
        history=history,
        targets=EvalTargets(**targets),
    )
