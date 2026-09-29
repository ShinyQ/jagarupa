"""Models API — the AI models actually observed in usage, plus the configured default.

Aggregated from the ``chat_usage`` container: call counts, average latency, and
uptime (derived from the success rate) are real. Fields the platform can't measure
(``version``, ``throughput`` cadence) use pragmatic values from the usage data.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.repositories.usage_repository import UsageRepository, get_usage_repository
from app.services.usage_metrics import time_range_cutoff

router = APIRouter(prefix="/models", tags=["models"])


class Model(BaseModel):
    id: str
    name: str
    provider: str
    version: str
    status: str
    latencyMs: int
    throughput: float
    uptime: float
    totalRequests: int
    costPerToken: float


@router.get("", response_model=list[Model])
async def list_models(
    repo: UsageRepository = Depends(get_usage_repository),
    settings: Settings = Depends(get_settings),
) -> list[Model]:
    docs = await repo.usage_since(time_range_cutoff("90d"))

    agg: dict[str, dict[str, int]] = {}
    for d in docs:
        model = d.get("model") or settings.default_model
        bucket = agg.setdefault(model, {"calls": 0, "latency": 0, "errors": 0})
        bucket["calls"] += 1
        bucket["latency"] += int(d.get("latencyMs") or 0)
        if d.get("status") != "success":
            bucket["errors"] += 1

    # Always surface the configured default model even if unused yet.
    agg.setdefault(settings.default_model, {"calls": 0, "latency": 0, "errors": 0})

    cost_per_token = round(settings.usage_cost_per_1k_tokens / 1000.0, 8)
    models = [
        Model(
            id=model,
            name=model,
            provider=settings.default_provider,
            version="—",
            status="active" if bucket["calls"] > 0 else "idle",
            latencyMs=int(bucket["latency"] / bucket["calls"]) if bucket["calls"] else 0,
            throughput=float(bucket["calls"]),
            uptime=round((1 - bucket["errors"] / bucket["calls"]) * 100, 2)
            if bucket["calls"]
            else 100.0,
            totalRequests=bucket["calls"],
            costPerToken=cost_per_token,
        )
        for model, bucket in agg.items()
    ]
    models.sort(key=lambda m: m.totalRequests, reverse=True)
    return models
