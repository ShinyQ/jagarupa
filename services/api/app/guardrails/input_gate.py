"""G1 input gate hook (FR-053, FR-054, research R12).

The default gate allows all input and records its decision; real checks (Prompt Shields,
moderation, `jr-id-terms`) plug in later behind the same protocol. Errors and timeouts fail closed.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Protocol

from app.core.ids import iso

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class GateInput:
    tenant_id: str
    user_id: str
    run_kind: str
    text_fields: dict[str, str] = field(default_factory=dict)
    locale: str = "id"


@dataclass(frozen=True)
class GateDecision:
    allow: bool
    reason_code: str
    gate_version: str
    checked_at: str = field(default_factory=iso)
    error: bool = False

    def as_doc(self) -> dict:
        return {
            "allow": self.allow,
            "reasonCode": self.reason_code,
            "gateVersion": self.gate_version,
            "checkedAt": self.checked_at,
        }


class InputGate(Protocol):
    version: str

    async def check(self, data: GateInput) -> GateDecision: ...


class AllowAllGate:
    version = "g1-noop-1"

    async def check(self, data: GateInput) -> GateDecision:  # noqa: ARG002 - hook point
        return GateDecision(allow=True, reason_code="ALLOWED", gate_version=self.version)


async def run_gate(gate: InputGate, data: GateInput, timeout_seconds: float) -> GateDecision:
    """Run the gate with a timeout; any error or timeout blocks with `G1_UNAVAILABLE`."""
    try:
        return await asyncio.wait_for(gate.check(data), timeout=timeout_seconds)
    except Exception as exc:  # noqa: BLE001 - fail closed on anything
        logger.warning("G1 gate failed closed: %s", type(exc).__name__)
        return GateDecision(
            allow=False,
            reason_code="G1_UNAVAILABLE",
            gate_version=getattr(gate, "version", "unknown"),
            error=True,
        )
