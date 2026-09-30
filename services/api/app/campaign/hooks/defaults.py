"""Install the default hook implementations (called by the api wiring for every Services build).
Feature registrations made with `hooks.register` keep precedence over these defaults."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.campaign import hooks
from app.campaign.hooks.brand_knowledge import DefaultBrandKnowledge
from app.campaign.hooks.composer import DefaultComposer
from app.campaign.hooks.final_gate import DefaultFinalGate
from app.campaign.hooks.guardian import DefaultGuardian
from app.campaign.hooks.rules import DefaultRules
from app.campaign.hooks.save_approval import DefaultSaveApproval

if TYPE_CHECKING:
    from app.brand.service import BrandService
    from app.campaign.repository import CampaignRepository


def install_defaults(
    *,
    brand: BrandService,
    repo: CampaignRepository,
    content_safety: Any = None,
    blocklists: list[str] | None = None,
) -> None:
    hooks.set_default("brand_knowledge", DefaultBrandKnowledge(brand))
    hooks.set_default("rules", DefaultRules(content_safety, blocklists))
    hooks.set_default("guardian", DefaultGuardian())
    hooks.set_default("composer", DefaultComposer())
    hooks.set_default("final_gate", DefaultFinalGate())
    hooks.set_default("save_approval", DefaultSaveApproval(repo))
