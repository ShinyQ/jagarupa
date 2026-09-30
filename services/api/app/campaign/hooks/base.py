"""Hook protocols of the campaign engine (contracts/README "Hook interfaces").

Later features (007 Guardian, 008 rules and playbook, 009 Composer, 010 approval) register their
implementations with `hooks.register(name, impl)` at api startup; the workflow only calls these
protocols and never imports a later feature. Every hook receives the `TenantContext` of the run.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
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
RulesStage = Literal["precheck", "copy", "in_loop", "final"]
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
    # 008: the run's pinned resolved rule set and run id (never part of the snapshot document).
    rules: Any = None
    run_id: str | None = None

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
    language and copy findings (stage `copy`).

    008 adds (all optional, defaults keep 006 callers working): `directives` (halal_mark,
    registration_text, ai_label), `required_disclaimers` and `rule_findings` (copy-rules.v1 and
    rule-finding.v1 dicts, including INFO findings and playbook citations), `rule_results`,
    `vision_rules` and `generation_constraints` for 007 and the Art Director, the pinned
    `pack_versions` and `rules_fingerprint`, the `stage`, the playbook guidance status and the
    full copy-rules.v1 `document`. `findings` stays the guardian-verdict.v1 shape (no INFO)."""

    disclaimers: list[dict[str, Any]] = field(default_factory=list)
    banned: dict[str, list[str]] = field(default_factory=dict)
    findings: list[Finding] = field(default_factory=list)
    directives: list[dict[str, Any]] = field(default_factory=list)
    required_disclaimers: list[dict[str, Any]] = field(default_factory=list)
    rule_findings: list[dict[str, Any]] = field(default_factory=list)
    rule_results: list[dict[str, Any]] = field(default_factory=list)
    vision_rules: list[dict[str, Any]] = field(default_factory=list)
    generation_constraints: list[dict[str, Any]] = field(default_factory=list)
    pack_versions: list[dict[str, Any]] = field(default_factory=list)
    rules_fingerprint: str | None = None
    stage: str | None = None
    playbook: dict[str, Any] | None = None
    document: dict[str, Any] | None = None


@dataclass
class RulesResolution:
    """Minimal resolution summary returned by `RulesHook.resolve` of the 006 default (no packs);
    the 008 `ResolvedRuleSet` exposes the same attributes (`fingerprint`, `pack_versions`,
    `advice_label`, `summary`, `event_data()`, `snapshot_doc(run_id)`)."""

    fingerprint: str
    pack_versions: list[dict[str, Any]] = field(default_factory=list)
    advice_label: bool = True
    summary: dict[str, Any] | None = None

    def event_data(self) -> dict[str, Any] | None:
        return None

    def snapshot_doc(self, run_id: str) -> dict[str, Any] | None:
        return None


@dataclass
class ScanResult:
    """Deterministic claims scan of free text (015 `RulesHook.scan_text`). `findings` are 008
    `rule-finding.v1` dicts with `field: transcript`, `detector: deterministic`, `target: user`
    and `evidence.{quote, start, end}` character offsets into the scanned text."""

    findings: list[dict[str, Any]] = field(default_factory=list)
    pack_versions: list[dict[str, Any]] = field(default_factory=list)
    fingerprint: str = ""


@dataclass
class ComposeResult:
    composition: Composition
    asset_ids: list[str] = field(default_factory=list)
    assets: list[dict[str, Any]] = field(default_factory=list)
    post_fixes_applied: list[str] = field(default_factory=list)
    # 009 additive: missing channels `{channelId, reason}`, per-channel status and catalog versions.
    missing: list[dict[str, str]] = field(default_factory=list)
    channels: list[dict[str, Any]] = field(default_factory=list)
    catalog: dict[str, Any] = field(default_factory=dict)
    post_fixes_not_applied: list[str] = field(default_factory=list)


@dataclass
class ComposeRun:
    """Run context for the Composer (009 additive keyword of `ComposerHook.compose`): exact text
    sources and references the hook cannot derive from the candidate alone. `emit(type, data)`
    appends a run event (`composer.asset_ready`, `composer.completed`)."""

    run_id: str
    brief: Any = None
    shot_spec: Any = None
    cutout: bytes | None = None
    product: dict[str, Any] = field(default_factory=dict)
    disclaimers: list[dict[str, Any]] = field(default_factory=list)
    directives: list[dict[str, Any]] = field(default_factory=list)
    emit: Any = None
    attempt: int = 1
    catalog_snapshot: dict[str, Any] | None = None
    only_channels: list[str] | None = None


@dataclass
class SaveResult:
    result_id: str
    approval: Literal["pending_approval", "not_applicable"] = "pending_approval"
    stored: bool = True


class BrandKnowledgeHook(Protocol):
    async def resolve(self, ctx: TenantContext, sku_cluster_id: str | None) -> BrandContext:
        """Raise `JrError("BRAND_KIT_NONE")` when the tenant has no active kit."""


class RulesHook(Protocol):
    """006 methods (`precheck`, `copy_checks`, signatures frozen) plus the 008 additive methods
    (contracts/README "Hook interfaces" of specs/008): `resolve`, `text_checks`, `vision_rules`,
    `generation_constraints` and `channel_checks`. Stages: precheck, copy, in_loop, final."""

    async def precheck(
        self, ctx: TenantContext, brief: CampaignBrief, brand: BrandContext | None
    ) -> list[PrecheckFinding]: ...

    async def copy_checks(
        self, ctx: TenantContext, copy: CopyPack | dict[str, Any], brief: Any, brand: BrandContext
    ) -> CopyRules: ...

    async def resolve(
        self,
        ctx: TenantContext,
        brand: BrandContext | None,
        brief: Any,
        at: date | None = None,
    ) -> Any:
        """Resolved rule set (`ResolvedRuleSet`, summary resolved-rules.v1) or a
        `RulesResolution`; raises `JrError("RULES_UNAVAILABLE")` when packs cannot load."""

    async def text_checks(
        self,
        ctx: TenantContext,
        texts: dict[str, str],
        brief: Any,
        brand: BrandContext,
        stage: RulesStage,
    ) -> CopyRules: ...

    async def vision_rules(
        self, ctx: TenantContext, brand: BrandContext, brief: Any, stage: RulesStage
    ) -> list[dict[str, Any]]: ...

    async def generation_constraints(
        self, ctx: TenantContext, brand: BrandContext, brief: Any
    ) -> list[dict[str, Any]]: ...

    async def channel_checks(
        self,
        ctx: TenantContext,
        composed: dict[str, Any],
        brand: BrandContext | None,
        ocr: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        """CH-001 to CH-027 results (`channel-check.v1` result dicts) for one composed asset,
        delegated to the 009 channel pack provider; `ocr` lines are `{text, box}` from 007."""
        ...

    async def scan_text(
        self,
        ctx: TenantContext,
        text: str,
        brand: BrandContext | None,
        product_category: str | None,
    ) -> ScanResult:
        """015 (additive): claims lexicons of the tenant's resolved packs over free text (the
        voice transcript). Optional for implementations: callers fall back to the default seed
        scan when a registered hook does not provide it."""
        ...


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
        *,
        run: ComposeRun | None = None,
    ) -> ComposeResult: ...


class FinalGate(Protocol):
    async def evaluate(
        self, ctx: TenantContext, composed: ComposeResult, brand: BrandContext
    ) -> GuardianVerdict: ...


class SaveApprovalHook(Protocol):
    async def save(
        self, ctx: TenantContext, result: dict[str, Any], audit: dict[str, Any]
    ) -> SaveResult: ...
