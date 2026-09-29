"""Analytics API — aggregates real chat usage records over a time window.

Call volume, latency, and error rate come straight from the ``chat_usage``
container; cost is estimated from tokens via the configured blended rate.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.repositories.usage_repository import UsageRepository, get_usage_repository
from app.services.usage_metrics import estimate_cost, time_range_cutoff

router = APIRouter(prefix="/analytics", tags=["analytics"])

TimeRangeQuery = Query(default="30d")


class AnalyticsOverview(BaseModel):
    totalCalls: int
    avgLatency: float
    errorRate: float
    totalCost: float


class ModelUsage(BaseModel):
    model: str
    calls: int
    tokens: int
    cost: float


@router.get("/overview", response_model=AnalyticsOverview)
async def get_overview(
    range: str = TimeRangeQuery,
    repo: UsageRepository = Depends(get_usage_repository),
    settings: Settings = Depends(get_settings),
) -> AnalyticsOverview:
    docs = await repo.usage_since(time_range_cutoff(range))
    total = len(docs)
    if total == 0:
        return AnalyticsOverview(totalCalls=0, avgLatency=0.0, errorRate=0.0, totalCost=0.0)

    latency_sum = sum(int(d.get("latencyMs") or 0) for d in docs)
    errors = sum(1 for d in docs if d.get("status") != "success")
    total_cost = sum(estimate_cost(int(d.get("totalTokens") or 0), settings) for d in docs)

    return AnalyticsOverview(
        totalCalls=total,
        avgLatency=round(latency_sum / total, 1),
        errorRate=round(errors / total, 4),
        totalCost=round(total_cost, 4),
    )


@router.get("/models", response_model=list[ModelUsage])
async def get_model_usage(
    range: str = TimeRangeQuery,
    repo: UsageRepository = Depends(get_usage_repository),
    settings: Settings = Depends(get_settings),
) -> list[ModelUsage]:
    docs = await repo.usage_since(time_range_cutoff(range))

    agg: dict[str, dict[str, int]] = {}
    for d in docs:
        model = d.get("model") or "unknown"
        bucket = agg.setdefault(model, {"calls": 0, "tokens": 0})
        bucket["calls"] += 1
        bucket["tokens"] += int(d.get("totalTokens") or 0)

    return [
        ModelUsage(
            model=model,
            calls=bucket["calls"],
            tokens=bucket["tokens"],
            cost=estimate_cost(bucket["tokens"], settings),
        )
        for model, bucket in sorted(agg.items(), key=lambda kv: -kv[1]["calls"])
    ]
