"""Hook protocols of the campaign engine (contracts/README "Hook interfaces").

Later features (007 Guardian, 008 rules and playbook, 009 Composer, 010 approval) register their
implementations with `hooks.register(name, impl)` at api startup; the workflow only calls these
protocols and never imports a later feature. Every hook receives the `TenantContext` of the run.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal, Protocol

if TYPE_CHECKING:
    from app.campaign.models import (
        CampaignBrief,
        Candidate,
        CopyPack,
        Finding,
        GuardianVerdict,
        PrecheckFinding,
        StructuredBrief,
    )
    from app.tenancy.context import TenantContext

GuardianStage = Literal["in_loop", "final"]
Composition = Literal["done", "pending", "failed", "not_applicable"]


@dataclass
class BrandContext:
    """Brand snapshot used by every later step of one run (FR-021). `kit_version` pins the 004
    version (immutable); the full brand is not duplicated into the snapshot document."""

    brand_id: str
    kit_version: int
    source: str
    register: str
    presets: list[dict[str, Any]]
    sapaan: str | None = None
    emoji_budget: int = 1
    rubric_id: str | None = None
    rubric_version: str | None = None
    rules_packs: list[dict[str, Any]] = field(default_factory=list)
    banned_terms: list[str] = field(default_factory=list)
    banned_groups: dict[str, dict[str, Any]] = field(default_factory=dict)
    product: dict[str, Any] = field(default_factory=dict)
    playbook_citations: list[dict[str, Any]] = field(default_factory=list)
    category: str | None = None
    rubric: dict[str, Any] = field(default_factory=dict)
    profile: dict[str, Any] = field(default_factory=dict)

    @property
    def default_preset(self) -> str | None:
        for preset in self.presets:
            if preset.get("default"):
                return preset["presetId"]
        return self.presets[0]["presetId"] if self.presets else None

    @property
    def preset_ids(self) -> list[str]:
        return [p["presetId"] for p in self.presets]

    @property
    def weights(self) -> dict[str, float]:
        return {p["presetId"]: float(p.get("weight") or 0.0) for p in self.presets}

    def snapshot_doc(self) -> dict[str, Any]:
        """Body of the `campaign_brand_snapshot` document (data-model section 2) without `id`,
        `tenantId`, `runId` and `createdAt`, which the caller adds."""
        return {
            "brandId": self.brand_id,
            "kitVersion": self.kit_version,
            "source": self.source,
            "rubricId": self.rubric_id,
            "rubricVersion": self.rubric_version,
            "rulesPacks": [
                {
                    "packId": p.get("packId"),
                    "version": p.get("version"),
                    "resolved": bool(p.get("resolved", False)),
                }
                for p in self.rules_packs
            ],
            "register": self.register,
            "sapaan": self.sapaan,
            "emojiBudget": self.emoji_budget,
            "presets": [
                {
                    "presetId": p["presetId"],
                    "default": bool(p.get("default")),
                    "lut": p.get("lut"),
                    "weight": p.get("weight"),
                }
                for p in self.presets
            ],
            "bannedTerms": list(self.banned_terms),
            "product": dict(self.product),
            "playbookCitations": [
                {k: c.get(k) for k in ("sourceId", "locator", "excerptHash")}
                for c in self.playbook_citations
            ],
        }


@dataclass
class CopyRules:
    """Rules for the Copywriter: required disclaimers as exact strings, banned phrase lists per
    language and copy findings (stage `copy`)."""

    disclaimers: list[dict[str, str]] = field(default_factory=list)
    banned: dict[str, list[str]] = field(default_factory=dict)
    findings: list[Finding] = field(default_factory=list)


@dataclass
class ComposeResult:
    composition: Composition
    asset_ids: list[str] = field(default_factory=list)
    assets: list[dict[str, Any]] = field(default_factory=list)
    post_fixes_applied: list[str] = field(default_factory=list)


@dataclass
class SaveResult:
    result_id: str
    approval: Literal["pending_approval", "not_applicable"] = "pending_approval"
    stored: bool = True


class BrandKnowledgeHook(Protocol):
    async def resolve(self, ctx: TenantContext, sku_cluster_id: str | None) -> BrandContext:
        """Raise `JrError("BRAND_KIT_NONE")` when the tenant has no active kit."""


class RulesHook(Protocol):
    async def precheck(
        self, ctx: TenantContext, brief: CampaignBrief, brand: BrandContext | None
    ) -> list[PrecheckFinding]: ...

    async def copy_checks(
        self, ctx: TenantContext, copy: CopyPack | dict[str, Any], brief: Any, brand: BrandContext
    ) -> CopyRules: ...


class GuardianGate(Protocol):
    async def evaluate(
        self,
        ctx: TenantContext,
        candidate: Candidate,
        structured_brief: StructuredBrief | None,
        brand: BrandContext,
        stage: GuardianStage,
        loop: int,
    ) -> GuardianVerdict: ...


class ComposerHook(Protocol):
    async def compose(
        self,
        ctx: TenantContext,
        candidate: Candidate | None,
        copy: CopyPack | None,
        brand: BrandContext,
        channels: list[str],
        post_fixes: list[Finding],
    ) -> ComposeResult: ...


class FinalGate(Protocol):
    async def evaluate(
        self, ctx: TenantContext, composed: ComposeResult, brand: BrandContext
    ) -> GuardianVerdict: ...


class SaveApprovalHook(Protocol):
    async def save(
        self, ctx: TenantContext, result: dict[str, Any], audit: dict[str, Any]
    ) -> SaveResult: ...
