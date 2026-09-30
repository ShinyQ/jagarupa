"""Run kind protocol and registry. Later features (brand kit, library ingest, campaign) register
their kinds here and reuse admission, queue, credits, events and SSE unchanged."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Protocol

from pydantic import BaseModel

if TYPE_CHECKING:
    from app.credits.pricing import PlatformConfig
    from app.tenancy.context import TenantContext

Emit = Callable[[str, dict[str, Any]], Awaitable[dict[str, Any]]]
Sleep = Callable[[float], Awaitable[None]]


class RunCancelled(Exception):
    """Raised by a kind when it observes the cancel flag; carries credits used so far."""

    def __init__(self, actual_credits: int = 0) -> None:
        super().__init__("cancelled")
        self.actual_credits = actual_credits


@dataclass
class KindResult:
    actual_credits: int
    result: dict[str, Any] = field(default_factory=dict)
    reason: str | None = None


@dataclass
class ExecutionContext:
    ctx: TenantContext
    run_id: str
    emit: Emit
    cancelled: Callable[[], bool]
    reserved: int = 0
    sleep: Sleep = asyncio.sleep


class RunKind(Protocol):
    name: str

    def validate_input(self, raw: BaseModel | dict[str, Any]) -> BaseModel: ...

    def estimate_credits(self, data: BaseModel, pricing: PlatformConfig) -> int: ...

    def gate_text(self, data: BaseModel) -> dict[str, str]:
        """User-provided free text passed to the G1 input gate."""

    async def execute(self, run: ExecutionContext, data: BaseModel) -> KindResult: ...


_REGISTRY: dict[str, RunKind] = {}


def register(kind: RunKind) -> RunKind:
    _REGISTRY[kind.name] = kind
    return kind


def get_kind(name: str) -> RunKind:
    return _REGISTRY[name]


def registered_kinds() -> list[str]:
    return sorted(_REGISTRY)
