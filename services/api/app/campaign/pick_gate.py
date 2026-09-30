"""In-process pick gate (T016, research R2, FR-039 to FR-041).

One gate per run awaiting a pick (single api replica). The pick endpoint resolves it once;
duplicates, late picks and picks after expiry raise `PICK_NOT_AWAITED`. While the run waits it may
release its shared capacity (`release`) and re-enter the fair queue on resume (`reacquire`); both
are callbacks supplied by the run kind. Gates are closed on every terminal path.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Literal

from app.core.errors import JrError

GateState = Literal["awaiting", "received", "auto", "cancelled"]
Callback = Callable[[], Awaitable[None]]


@dataclass(frozen=True)
class PickOutcome:
    """`candidate_id` None with `auto=True` means the gate expired (auto-pick rule applies);
    `cancelled=True` means the run was cancelled while waiting."""

    candidate_id: str | None
    by: str | None
    chips: list[dict[str, str]] = field(default_factory=list)
    auto: bool = False
    cancelled: bool = False


class PickGate:
    def __init__(
        self, tenant_id: str, run_id: str, candidate_ids: list[str], expires_at: str
    ) -> None:
        self.tenant_id = tenant_id
        self.run_id = run_id
        self.candidate_ids = list(candidate_ids)
        self.expires_at = expires_at
        self.state: GateState = "awaiting"
        self._future: asyncio.Future[PickOutcome] = asyncio.get_running_loop().create_future()

    @property
    def awaiting(self) -> bool:
        return self.state == "awaiting" and not self._future.done()

    def submit(
        self, candidate_id: str, user_id: str, chips: list[dict[str, str]] | None = None
    ) -> None:
        if not self.awaiting:
            raise JrError("PICK_NOT_AWAITED", details={"state": self.state})
        if candidate_id not in self.candidate_ids:
            raise JrError("CANDIDATE_NOT_FOUND")
        self.state = "received"
        self._future.set_result(
            PickOutcome(candidate_id=candidate_id, by=user_id, chips=list(chips or []))
        )

    def cancel(self) -> None:
        if self.awaiting:
            self.state = "cancelled"
            self._future.set_result(PickOutcome(candidate_id=None, by=None, cancelled=True))

    async def wait(
        self,
        timeout_s: float,
        *,
        release: Callback | None = None,
        reacquire: Callback | None = None,
    ) -> PickOutcome:
        if release is not None:
            await release()
        try:
            try:
                return await asyncio.wait_for(asyncio.shield(self._future), timeout=timeout_s)
            except TimeoutError:
                if self._future.done():
                    return self._future.result()
                self.state = "auto"
                outcome = PickOutcome(candidate_id=None, by=None, auto=True)
                self._future.set_result(outcome)
                return outcome
        finally:
            if reacquire is not None and self.state != "cancelled":
                await reacquire()


class PickGateRegistry:
    def __init__(self) -> None:
        self._gates: dict[str, PickGate] = {}

    def open(
        self, tenant_id: str, run_id: str, candidate_ids: list[str], expires_at: str
    ) -> PickGate:
        self.close(run_id)
        gate = PickGate(tenant_id, run_id, candidate_ids, expires_at)
        self._gates[run_id] = gate
        return gate

    def get(self, tenant_id: str, run_id: str) -> PickGate | None:
        gate = self._gates.get(run_id)
        return gate if gate is not None and gate.tenant_id == tenant_id else None

    def close(self, run_id: str) -> None:
        gate = self._gates.pop(run_id, None)
        if gate is not None:
            with contextlib.suppress(Exception):
                gate.cancel()

    def __len__(self) -> int:
        return len(self._gates)
