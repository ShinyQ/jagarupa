"""Value reducer (T031, research R12, FR-030).

Assets made = composed assets (status `composed`) the seller approved: the 010 `approved` flag on
the asset, an approved 010 `approval_request` listing the asset, or the run's `campaign_result`
with `approval == "approved"`. Money saved = assets made x baseline IDR per asset minus the actual
cost of the producing runs, floored at zero; null when no asset was made.
"""

from __future__ import annotations

from typing import Any

from app.health.models import Value
from app.health.reducers.cost import RunCost


def approved_assets(
    composed: list[dict[str, Any]],
    results: list[dict[str, Any]],
    approvals: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    approved_runs = {str(r.get("runId")) for r in results if r.get("approval") == "approved"}
    approved_ids: set[str] = set()
    for request in approvals:
        if request.get("state") == "approved":
            for item in request.get("assets") or []:
                if isinstance(item, dict) and item.get("composedAssetId"):
                    approved_ids.add(str(item["composedAssetId"]))
    return [
        d
        for d in composed
        if d.get("status") == "composed"
        and (
            d.get("approved") is True
            or str(d.get("id")) in approved_ids
            or str(d.get("runId")) in approved_runs
        )
    ]


def value(
    assets: list[dict[str, Any]],
    costs: dict[str, RunCost],
    baseline_idr: float,
    model_version: str,
) -> Value:
    made = len(assets)
    if not made:
        return Value(idr=None, assetsMade=0, modelVersion=model_version)
    producing = {str(a.get("runId")) for a in assets}
    spent = sum(costs[r].idr for r in producing if r in costs)
    return Value(
        idr=round(max(0.0, made * baseline_idr - spent), 0),
        assetsMade=made,
        modelVersion=model_version,
    )
