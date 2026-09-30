"""Campaign engine dependencies (built once by the api wiring, shared by every run).

The workflow gets its collaborators from here, never from module globals: the tenant always comes
from the `TenantContext` passed per call, never from a field of these services.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from app.campaign.pick_gate import PickGateRegistry

if TYPE_CHECKING:
    from app.brand.service import BrandService
    from app.campaign.agents import CampaignAgents
    from app.campaign.repository import CampaignRepository
    from app.campaign.storage import CandidateStorage
    from app.core.config import Settings
    from app.guardrails.tool_output import ToolOutputGuard
    from app.images.service import ImageService
    from app.images.usage import UsageRepository
    from app.library.service import LibraryService
    from app.runs.events import EventStore
    from app.runs.service import RunService
    from app.tenancy.audit import AuditWriter


@dataclass
class CampaignDeps:
    settings: Settings
    repo: CampaignRepository
    storage: CandidateStorage
    images: ImageService | None
    brand: BrandService | None
    library: LibraryService | None
    runs: RunService
    audit: AuditWriter
    events: EventStore
    agents: CampaignAgents
    pick_gates: PickGateRegistry = field(default_factory=PickGateRegistry)
    g3: ToolOutputGuard | None = None
    usage: UsageRepository | None = None
    # 011: MCP-backed save and style memory with in-process fallback (`McpBackedServices`).
    campaign_library: Any = None
    clock: Callable[[], float] = time.monotonic
    # Optional random source for preset rotation (tests pass a seeded one).
    rng: Any = None
    # 015 voice brief service (admission check and provenance); None when voice is not wired.
    voice: Any = None
    # 010 approval service (`brief.revisionOf` admission check); None when approval is not wired.
    approvals: Any = None
