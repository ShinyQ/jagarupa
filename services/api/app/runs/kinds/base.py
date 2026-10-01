"""Run kind protocol and registry. Later features (brand kit, library ingest, campaign) register
their kinds here and reuse admission, queue, credits, events and SSE unchanged."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Protocol

from pydantic import BaseModel, ConfigDict, Field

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


class RunFailed(Exception):
    """Raised by a kind to end the run with a stable failure code. Unused credits are refunded:
    `actual_credits` (operations already completed, for example image renders before a deadline)
    is settled and the rest refunded. `state="blocked"` is used when a guardrail stopped the run
    (`guardrail.blocked` emitted); safety blocks always refund in full."""

    def __init__(
        self,
        code: str,
        reason: str = "kind_failed",
        state: str = "failed",
        actual_credits: int = 0,
    ) -> None:
        super().__init__(code)
        self.code = code
        self.reason = reason
        self.state = state
        self.actual_credits = actual_credits


@dataclass
class KindResult:
    actual_credits: int
    result: dict[str, Any] = field(default_factory=dict)
    reason: str | None = None
    # Run total model and image cost in USD for `jagarupa.cost_usd_total` (016), when known.
    cost_usd: float | None = None


@dataclass
class ExecutionContext:
    ctx: TenantContext
    run_id: str
    emit: Emit
    cancelled: Callable[[], bool]
    reserved: int = 0
    sleep: Sleep = asyncio.sleep
    # Run document `image` block for image-producing kinds (feature 005); mutations are persisted
    # with the terminal write.
    image: dict[str, Any] | None = None
    # Run document `campaign` block (feature 006), persisted like `image`; `save()` writes the run
    # document now (for example the pick state) instead of waiting for the terminal write.
    campaign: dict[str, Any] | None = None
    save: Callable[[], Awaitable[None]] | None = None


class RunKind(Protocol):
    name: str

    def validate_input(self, raw: BaseModel | dict[str, Any]) -> BaseModel: ...

    def estimate_credits(self, data: BaseModel, pricing: PlatformConfig) -> int: ...

    def gate_text(self, data: BaseModel) -> dict[str, str]:
        """User-provided free text passed to the G1 input gate."""

    async def execute(self, run: ExecutionContext, data: BaseModel) -> KindResult: ...


class ImageKindInput(BaseModel):
    """Base input of image-producing kinds (FR-008): optional requested engine and per-run
    fallback consent; absent values take the tenant default and the tenant setting."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    imageEngine: str | None = Field(default=None, pattern=r"^[A-Za-z0-9][A-Za-z0-9.-]{2,40}$")
    allowFallback: bool | None = None


class ImageKind(Protocol):
    """Kinds with `produces_images = True` implement `image_request`; admission resolves the
    engine and adds the image credits to the base price before reserving (feature 005). A kind
    may also implement `needs_images(data) -> bool` to skip engine resolution for one input
    (006: briefs whose channels are all non-generative)."""

    produces_images: bool

    def image_request(self, data: BaseModel) -> tuple[str | None, bool | None, Any]:
        """(requested engine, fallback consent, RenderPlan)."""


class AdmissionHooks(Protocol):
    """Optional kind hooks around admission (brand kit caps and pointers). `before_admit` checks
    only; `after_admit` runs before the run document is written and may refuse the run."""

    async def before_admit(self, ctx: TenantContext, data: BaseModel) -> None: ...

    async def after_admit(self, ctx: TenantContext, data: BaseModel, run_id: str) -> None: ...

    def run_block(self, data: BaseModel) -> dict[str, Any] | None:
        """Initial `campaign` block of the run document (feature 006)."""

    def max_active_runs(self, data: BaseModel) -> int | None:
        """Per-tenant active runs for this kind; admission uses min(this, plan)."""


_REGISTRY: dict[str, RunKind] = {}


def register(kind: RunKind) -> RunKind:
    _REGISTRY[kind.name] = kind
    return kind


def get_kind(name: str) -> RunKind:
    return _REGISTRY[name]


def registered_kinds() -> list[str]:
    return sorted(_REGISTRY)
