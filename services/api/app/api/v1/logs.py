"""Logs API — conversation logs derived from real chat usage records.

Reads the ``chat_usage`` container (one document per completed chat turn), so the
transcripts, model, tokens, latency, and status are all real data captured by the
chat endpoint. Cost is estimated from tokens via the configured blended rate.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.repositories.usage_repository import UsageRepository, get_usage_repository
from app.services.usage_metrics import estimate_cost

router = APIRouter(prefix="/logs", tags=["logs"])


class ConversationLog(BaseModel):
    id: str
    timestamp: str
    userId: str
    model: str
    status: str
    inputTokens: int
    outputTokens: int
    latencyMs: int
    cost: float
    input: str
    output: str


class LogsResponse(BaseModel):
    logs: list[ConversationLog]
    total: int


@router.get("", response_model=LogsResponse)
async def search_logs(
    query: str | None = None,
    status: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100, alias="pageSize"),
    repo: UsageRepository = Depends(get_usage_repository),
    settings: Settings = Depends(get_settings),
) -> LogsResponse:
    offset = (page - 1) * page_size
    docs = await repo.list_logs(status=status, search=query, limit=page_size, offset=offset)
    total = await repo.count_logs(status=status, search=query)

    logs = [
        ConversationLog(
            id=d.get("id", ""),
            timestamp=d.get("timestamp", ""),
            userId=d.get("userId", ""),
            model=d.get("model", ""),
            status=d.get("status", "success"),
            inputTokens=int(d.get("inputTokens") or 0),
            outputTokens=int(d.get("outputTokens") or 0),
            latencyMs=int(d.get("latencyMs") or 0),
            cost=estimate_cost(int(d.get("totalTokens") or 0), settings),
            input=d.get("input", ""),
            output=d.get("output", ""),
        )
        for d in docs
    ]
    return LogsResponse(logs=logs, total=total)
