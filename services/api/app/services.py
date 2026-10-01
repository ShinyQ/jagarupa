"""Composition root: repositories plus the services built on them.

Production wires Cosmos repositories (`Services.from_cosmos`); tests pass in-process doubles of
the same repository protocols (`tests/conftest.py`). There is no runtime mock mode.
"""

from __future__ import annotations

import asyncio
import inspect
import logging
from dataclasses import dataclass, field
from typing import Any

from app.audit.service import AuditService
from app.brand.ai import BrandModel
from app.brand.catalogs import catalogs as brand_catalogs
from app.brand.ports import BrandDeps
from app.brand.reconciler import BrandReconciler
from app.brand.repository import BrandRepository
from app.brand.service import BrandService
from app.brand.storage import BrandBlobStore
from app.campaign import hooks as campaign_hooks
from app.campaign.agents import CampaignAgents, StructuredAgent, StructuredChat, check_model_policy
from app.campaign.deps import CampaignDeps
from app.campaign.hooks.defaults import install_defaults as install_campaign_hooks
from app.campaign.repository import CampaignRepository
from app.campaign.service import CampaignService
from app.campaign.storage import CandidateStorage
from app.composer.storage import ComposerStorage
from app.core.caller_auth import CallerVerifier, EntraCallerVerifier
from app.core.config import Settings
from app.credits.ledger import CreditLedger
from app.credits.pricing import PlatformConfig
from app.credits.repository import CosmosLedgerRepository, LedgerRepository
from app.db.cosmos import CosmosDb
from app.guardrails.input_gate import AllowAllGate, InputGate, unconfigured_gate
from app.guardrails.tool_output import PromptShield, ToolOutputGuard
from app.images.catalog import ImageCatalog
from app.images.limiter import GateRegistry
from app.images.pricing import PriceTable, Pricing
from app.images.providers.registry import ProviderRegistry
from app.images.quality import ImagePolicy
from app.images.repository import GenerationRepository
from app.images.safety import ContentSafetyPort, ImageSafety
from app.images.scenes import SceneCatalog
from app.images.service import ImageService
from app.images.storage import ImageBlobStore
from app.images.usage import UsageRepository
from app.library.config import load_library_config
from app.library.ports import (
    AiClients,
    LibraryBlobStore,
    LibraryDeps,
    LibraryRepository,
    LibrarySearchIndex,
)
from app.library.reconciler import LibraryReconciler
from app.library.service import LibraryService
from app.planner.facade import Planner, build_planner
from app.planner.repository import PlannerRepository
from app.queue.fair_queue import FairQueue
from app.rules.hook_impl import RulesHookImpl
from app.rules.llm import RulesJudge
from app.rules.slop import PackSlopDefinitionProvider, set_slop_provider
from app.rules.store import CosmosPackRepository, PackStore
from app.runs.events import EventStore
from app.runs.kinds import self_test  # noqa: F401 - registers the self_test kind
from app.runs.kinds.base import Sleep, register
from app.runs.kinds.brand_kit import BrandKitKind
from app.runs.kinds.campaign import CampaignKind
from app.runs.kinds.campaign_replay import CampaignReplayKind
from app.runs.kinds.image_probe import ImageProbeKind
from app.runs.kinds.library_ingest import LibraryIngestKind
from app.runs.repository import (
    CosmosEventRepository,
    CosmosRunRepository,
    EventRepository,
    RunRepository,
)
from app.runs.service import RunService
from app.tenancy.audit import AuditRepository, AuditWriter, CosmosAuditRepository
from app.tenancy.password import PasswordAuthService
from app.tenancy.repository import (
    CosmosTenantRepository,
    CosmosUserRepository,
    TenantRepository,
    UserRepository,
)
from app.tenancy.service import TenancyService

logger = logging.getLogger(__name__)


@dataclass
class Services:
    settings: Settings
    tenants: TenantRepository
    users: UserRepository
    run_repo: RunRepository
    event_repo: EventRepository
    ledger_repo: LedgerRepository
    audit_repo: AuditRepository
    caller_verifier: CallerVerifier
    gate: InputGate = field(default_factory=AllowAllGate)
    sleep: Sleep = asyncio.sleep
    closer: Any = None
    library_repo: LibraryRepository | None = None
    library_blobs: LibraryBlobStore | None = None
    library_search: LibrarySearchIndex | None = None
    library_ai: AiClients | None = None
    brand_repo: BrandRepository | None = None
    brand_blobs: BrandBlobStore | None = None
    brand_model: BrandModel | None = None
    image_generations: GenerationRepository | None = None
    image_usage: UsageRepository | None = None
    image_blobs: ImageBlobStore | None = None
    content_safety: ContentSafetyPort | None = None
    image_registry_options: dict[str, Any] = field(default_factory=dict)
    campaign_repo: CampaignRepository | None = None
    campaign_storage: CandidateStorage | None = None
    campaign_agents: CampaignAgents | None = None
    campaign_chat: StructuredChat | None = None
    prompt_shield: PromptShield | None = None
    # Feature 011: campaign library records, search, MCP client signer and token verifier keys.
    campaign_library_repo: Any = None
    campaign_search: Any = None
    mcp_signer: Any = None
    mcp_public_keys: Any = None
    mcp_transport: Any = None
    composer_storage: ComposerStorage | None = None
    guardian_repo: Any = None
    guardian_evidence: Any = None
    guardian_read: Any = None
    guardian_embed: Any = None
    # Feature 008: rules pack store (Cosmos `rules_packs`), UMKM playbook retriever and the
    # "Tanya aturan" ask service. No store keeps the 006 default rules hook.
    rules_store: PackStore | None = None
    playbook: Any = None
    playbook_ask: Any = None
    rules_judge: Any = None
    planner_repo: PlannerRepository | None = None
    # Feature 010: approvals container (requests, notifications); optional 008 confirmation port.
    approval_repo: Any = None
    rule_confirmations: Any = None
    # Feature 016: eval stores (`tenants`/_platform and `runs`/eval tenant) and platform blobs.
    eval_platform_store: Any = None
    eval_results_store: Any = None
    eval_blobs: Any = None
    # Feature 013: read-only health sources (CosmosHealthSources or a test double of it).
    health_sources: Any = None

    def __post_init__(self) -> None:
        self.platform = PlatformConfig.load(self.settings.platform_config_path)
        self.image_policy = ImagePolicy.load(self.settings.platform_config_path)
        self.catalog = ImageCatalog.load(self.settings)
        self.catalog.auto_fallback_default = self.image_policy.auto_fallback_default
        self.pricing = Pricing(
            PriceTable.load(self.settings.image_pricing_path), self.image_policy, self.catalog
        )
        self.audit_service = AuditService(self.audit_repo)
        self.audit = AuditWriter(self.audit_repo, self.audit_service)
        self.ledger = CreditLedger(self.ledger_repo)
        self.events = EventStore(self.event_repo)
        # 016: the eval tenant runs at background priority (FR-013).
        self.queue = FairQueue(
            self.settings.run_global_concurrency,
            background_tenants=(self.settings.eval_tenant_id,),
        )
        self.runs = RunService(
            runs=self.run_repo,
            events=self.events,
            ledger=self.ledger,
            queue=self.queue,
            gate=self.gate,
            audit=self.audit,
            platform=self.platform,
            settings=self.settings,
            sleep=self.sleep,
        )
        self.tenancy = TenancyService(
            tenants=self.tenants,
            users=self.users,
            ledger=self.ledger,
            audit=self.audit,
            catalog=self.catalog,
            platform=self.platform,
            settings=self.settings,
        )
        self.password_auth = PasswordAuthService(
            users=self.users, tenants=self.tenants, audit=self.audit, settings=self.settings
        )
        self.images: ImageService | None = None
        self._wire_images()
        self.brand: BrandService | None = None
        self.brand_deps: BrandDeps | None = None
        self.brand_reconciler: BrandReconciler | None = None
        self.library_deps: LibraryDeps | None = None
        self.library: LibraryService | None = None
        self.library_reconciler: LibraryReconciler | None = None
        if (
            self.library_repo is not None
            and self.library_blobs is not None
            and self.library_search is not None
            and self.library_ai is not None
        ):
            self.library_deps = LibraryDeps(
                settings=self.settings,
                config=load_library_config(str(self.settings.library_config_path)),
                repo=self.library_repo,
                blobs=self.library_blobs,
                search=self.library_search,
                ai=self.library_ai,
                audit=self.audit,
            )
            self.library = LibraryService(self.library_deps, self.runs)
            self.library_reconciler = LibraryReconciler(self.library_deps, self.tenants, self.runs)
            ingest_kind = LibraryIngestKind(self.library_deps)
            register(ingest_kind)
            self._wire_brand(ingest_kind)
        self.campaign_deps: CampaignDeps | None = None
        self.campaign: CampaignService | None = None
        self.campaign_library: Any = None
        self.final_assets: Any = None
        self.mcp_client: Any = None
        self.mcp_services: Any = None
        self._wire_campaign_library()
        self._wire_campaign()
        self._wire_composer()
        self.rules: RulesHookImpl | None = None
        self._wire_rules()
        self.guardian: Any = None
        self._wire_guardian()
        self.planner: Planner | None = None
        if self.planner_repo is not None:
            # Feature 014: calendar and settings work alone; plans need the campaign engine.
            self.planner = build_planner(
                settings=self.settings,
                repo=self.planner_repo,
                runs=self.runs,
                tenants=self.tenants,
                audit=self.audit,
                gate=self.gate,
                campaign=self.campaign_deps,
            )
            if self.campaign_library is not None:
                from app.planner import ports as planner_ports
                from app.planner.ports import CampaignLibraryStyleRefs

                planner_ports.register(
                    "style_refs", CampaignLibraryStyleRefs(self.campaign_library)
                )
        self._wire_approval()
        self.eval: Any = None
        self.eval_scheduler: Any = None
        self._wire_eval()
        self.health: Any = None
        self.ops_health: Any = None
        self._wire_health()

    def _wire_images(self) -> None:
        """Feature 005: the image engine layer and the `image_probe` run kind."""
        if self.image_generations is None or self.image_usage is None or self.image_blobs is None:
            return
        safety = ImageSafety(self.content_safety, self.settings.content_safety_blocklist_names)
        self.images = ImageService(
            catalog=self.catalog,
            pricing=self.pricing,
            policy=self.image_policy,
            scenes=SceneCatalog.load(self.settings.image_probe_scenes_path),
            registry=ProviderRegistry(
                self.catalog,
                safety,
                timeout=self.image_policy.client_timeout_seconds,
                **self.image_registry_options,
            ),
            gates=GateRegistry(background_tenants=(self.settings.eval_tenant_id,)),
            generations=self.image_generations,
            usage=self.image_usage,
            blobs=self.image_blobs,
            audit=self.audit,
            safety=safety,
        )
        self.runs.images = self.images
        register(ImageProbeKind(self.images, self.platform))

    def _wire_brand(self, ingest_kind: LibraryIngestKind) -> None:
        """Feature 004: the brand slice needs the library (inputs, segmenter) and a model."""
        if (
            self.brand_repo is None
            or self.brand_blobs is None
            or self.brand_model is None
            or self.library_deps is None
        ):
            return
        self.brand_deps = BrandDeps(
            settings=self.settings,
            catalogs=brand_catalogs(),
            repo=self.brand_repo,
            blobs=self.brand_blobs,
            library=self.library_deps,
            model=self.brand_model,
            audit=self.audit,
            users=self.users,
        )
        self.brand = BrandService(self.brand_deps, self.runs)
        self.brand_reconciler = BrandReconciler(self.brand_deps, self.brand, self.tenants)
        register(BrandKitKind(self.brand_deps, self.brand))
        ingest_kind.after_success = self.brand.on_library_ingest_succeeded

    def _wire_campaign_library(self) -> None:
        """Feature 011: campaign library, final assets and the MCP-backed workflow services."""
        if self.campaign_library_repo is None:
            return
        from app.campaign_library.config import load_config
        from app.campaign_library.final_assets import FinalAssetService
        from app.campaign_library.service import CampaignLibraryService
        from app.mcp_client.client import McpClient
        from app.mcp_client.fallback import McpBackedServices
        from app.mcp_client.token_issuer import TenantTokenIssuer

        config = load_config(self.settings.campaign_library_config_path)
        self.final_assets = FinalAssetService(
            self.campaign_library_repo, self.campaign_search, self.audit
        )
        self.campaign_library = CampaignLibraryService(
            self.campaign_library_repo,
            self.campaign_search,
            config,
            library=self.library,
            blobs=self.library_blobs,
            final_assets=self.final_assets,
        )
        settings = self.settings
        if (
            settings.mcp_client_enabled
            and settings.mcp_server_url
            and settings.mcp_api_key
            and self.mcp_signer is not None
        ):
            self.mcp_client = McpClient(
                settings.mcp_server_url,
                settings.mcp_api_key,
                TenantTokenIssuer(
                    self.mcp_signer,
                    lifetime=config.token_lifetime_seconds,
                    refresh_before=config.token_refresh_before_seconds,
                ),
                timeout=settings.mcp_call_timeout_seconds,
                protocol_version=config.protocol_version,
                transport=self.mcp_transport,
            )
        self.mcp_services = McpBackedServices(
            self.mcp_client, self.campaign_library, self.final_assets
        )
        if self.library_reconciler is not None:
            self.library_reconciler.after_tenant.append(self.campaign_library.reconcile)

    def _wire_campaign(self) -> None:
        """Feature 006: the campaign engine needs images, brand, library, campaign storage and
        the agents (`campaign_agents`, or a `campaign_chat` transport wrapped here)."""
        check_model_policy(self.settings)
        agents = self.campaign_agents
        if agents is None and self.campaign_chat is not None:
            agents = StructuredAgent(
                self.campaign_chat,
                deployment=self.settings.aoai_deployment_chat,
                effort=self.settings.chat_reasoning_effort,
                fallback_deployment=self.settings.aoai_deployment_chat_fallback,
                fallback_effort=self.settings.fallback_reasoning_effort,
                timeout=self.settings.campaign_agent_timeout_seconds,
            )
        if (
            self.images is None
            or self.brand is None
            or self.library is None
            or self.campaign_repo is None
            or self.campaign_storage is None
            or agents is None
        ):
            return
        install_campaign_hooks(
            brand=self.brand,
            repo=self.campaign_repo,
            content_safety=self.content_safety,
            blocklists=self.settings.content_safety_blocklist_names,
        )
        self.campaign_deps = CampaignDeps(
            settings=self.settings,
            repo=self.campaign_repo,
            storage=self.campaign_storage,
            images=self.images,
            brand=self.brand,
            library=self.library,
            runs=self.runs,
            audit=self.audit,
            events=self.events,
            agents=agents,
            g3=ToolOutputGuard(self.prompt_shield, self.audit),
            usage=self.image_usage,
            campaign_library=self.mcp_services,
        )
        register(CampaignKind(self.campaign_deps))
        register(CampaignReplayKind(self.campaign_deps))
        self.campaign = CampaignService(self.campaign_deps)

    def _wire_rules(self) -> None:
        """Feature 008: the rules packs hook replaces the 006 default rules hook, and the 004
        resolve reports the pack versions it uses (FR-017)."""
        if self.rules_store is None:
            return
        judge = self.rules_judge
        chat = self.campaign_chat
        if chat is None and isinstance(self.campaign_agents, StructuredAgent):
            chat = self.campaign_agents.chat
        if judge is None and chat is not None:
            judge = RulesJudge.from_chat(chat, self.settings, usage=self.image_usage)
        self.rules = RulesHookImpl(self.rules_store, playbook=self.playbook, judge=judge)
        campaign_hooks.register("rules", self.rules)
        slop = PackSlopDefinitionProvider(self.rules_store)
        set_slop_provider(slop)
        # 007 reads the Slop Detector definition through its provider seam.
        from app.guardian.definition import parse_definition, register_definition_provider

        class _GuardianSlop:
            async def get(self, ctx: Any) -> Any:
                del ctx
                return parse_definition(slop.get())

        register_definition_provider(_GuardianSlop())
        if self.brand is not None:
            self.brand.pack_lookup = self.rules_store.latest_version

    def _wire_composer(self) -> None:
        """Feature 009: channel pack catalog, channel checks, the Composer hook and listing pack
        export. The Composer hook replaces the 006 default only when the campaign engine and the
        composer storage are wired."""
        from app.channels.wiring import build_channels
        from app.composer.wiring import build_composer

        self.channels = build_channels(self)
        self.composer = build_composer(self)

    def _wire_guardian(self) -> None:
        """Feature 007: the Guardian registers the in-loop and final-stage gates of 006.
        Without a Guardian repository (or the campaign engine) the 006 defaults stay installed
        (`not_evaluated`, never a pass)."""
        from app.campaign import hooks

        if self.campaign_deps is None or self.guardian_repo is None:
            for name in ("guardian", "final_gate"):
                hooks.unregister(name)
            return
        from app.guardian.calibration import load_calibration
        from app.guardian.definition import (
            definition_provider,
            load_gates,
            load_messages,
        )
        from app.guardian.engine import GuardianDeps, GuardianEngine
        from app.guardian.hooks_impl import install
        from app.guardian.vision.judge import VisionJudges

        chat = self.campaign_chat or getattr(self.campaign_agents, "chat", None)
        judges = (
            VisionJudges(chat, self.settings, self.settings.campaign_agent_timeout_seconds)
            if chat is not None
            else None
        )
        deps = GuardianDeps(
            settings=self.settings,
            repo=self.guardian_repo,
            definitions=definition_provider(),
            calibration=load_calibration(),
            gates=load_gates(),
            messages=load_messages(),
            evidence=self.guardian_evidence,
            read=self.guardian_read,
            embed=self.guardian_embed,
            judges=judges,
            safety_screen=self.content_safety,
            usage=self.image_usage,
            audit=self.audit,
            code_slots=asyncio.Semaphore(self.settings.guardian_code_workers),
        )
        self.guardian = GuardianEngine(deps)
        install(
            self.guardian,
            self.campaign_storage,
            self.library,
            self.guardian_evidence,
            self.run_repo,
        )

    def _wire_approval(self) -> None:
        """Feature 010: approval service, audit viewer and the save and approval hook."""
        from app.approval.wiring import build_approval

        self.approval = build_approval(self)

    def _wire_eval(self) -> None:
        """Feature 016: eval repository, runner facade and scheduler (platform partition and the
        eval tenant only)."""
        if self.eval_platform_store is None or self.eval_results_store is None:
            return
        from app.eval.events import EvalEventStore
        from app.eval.repository import EvalRepository
        from app.eval.runner import EvalService
        from app.eval.scheduler import EvalScheduler

        repo = EvalRepository(self.eval_platform_store, self.eval_results_store)
        self.eval = EvalService(self, repo, EvalEventStore(self.event_repo), self.eval_blobs)
        self.eval_scheduler = EvalScheduler(self.eval)
        if self.images is not None:
            from app.eval.baseline_kind import EvalBaselineKind

            register(EvalBaselineKind(self))

    def _wire_health(self) -> None:
        """Feature 013: brand health dashboard (tenant and operator services, one cache)."""
        if self.health_sources is None:
            return
        from app.channels.catalog import catalog as channel_catalog
        from app.health.config import HealthConfig
        from app.health.ops import OperatorHealthService
        from app.health.reducers.cost import FxTable
        from app.health.service import HealthService

        config = HealthConfig.from_settings(self.settings)
        self.health_sources.max_docs = config.metrics.max_docs
        self.health = HealthService(
            self.health_sources,
            config,
            FxTable.from_pricing(self.pricing),
            self.catalog,
            channel_catalog(),
            self.audit,
        )
        self.ops_health = OperatorHealthService(
            self.health, self.health_sources, self.audit, self.settings
        )

    @classmethod
    def from_cosmos(cls, settings: Settings) -> Services:
        settings.require_runtime()
        from app.approval.repository import CosmosApprovalRepository
        from app.brand.ai import build_brand_model
        from app.brand.repository import CosmosBrandRepository
        from app.brand.storage import AzureBrandBlobStore
        from app.campaign.agents import build_agents
        from app.campaign.repository import CosmosCampaignRepository
        from app.campaign.storage import AzureCandidateStorage
        from app.composer.storage import AzureComposerStorage
        from app.core.azure_auth import cognitive_credential, key_for_endpoint
        from app.eval.blobs import AzureEvalBlobStore
        from app.eval.repository import CosmosDocStore
        from app.guardrails.image_safety import ContentSafetyScreen
        from app.guardrails.tool_output import ContentSafetyPromptShield
        from app.images.repository import CosmosGenerationRepository
        from app.images.storage import AzureImageBlobStore
        from app.images.usage import CosmosUsageRepository
        from app.library.ai import build_ai_clients
        from app.library.repository import CosmosLibraryRepository
        from app.library.search.client import AzureLibrarySearchIndex
        from app.library.storage import BlobLibraryStore
        from app.planner.repository import CosmosPlannerRepository

        keys = settings.keys_mode
        db = CosmosDb.connect(settings)
        content_safety = None
        prompt_shield = None
        gate: InputGate = unconfigured_gate(settings.app_env)
        if settings.azure_content_safety_endpoint:
            from app.guardrails.input_gate import ContentSafetyGate, ContentSafetyTextClient

            content_safety = ContentSafetyScreen(
                settings.azure_content_safety_endpoint, cognitive_credential(settings, "ai")
            )
            # Identity mode: each REST client lazily builds its own Entra credential (unchanged).
            shield_credential = cognitive_credential(settings, "ai") if keys else None
            gate_credential = cognitive_credential(settings, "ai") if keys else None
            prompt_shield = ContentSafetyPromptShield(
                settings.azure_content_safety_endpoint, shield_credential
            )
            # Real G1 (feature 006, research R8): Prompt Shields, text analysis with the
            # jr-id-terms and jr-brand-banned blocklists and the name check; fails closed.
            gate = ContentSafetyGate(
                ContentSafetyTextClient(settings.azure_content_safety_endpoint, gate_credential),
                blocklists=settings.content_safety_blocklist_names,
            )
        elif isinstance(gate, AllowAllGate):
            logger.warning("AZURE_CONTENT_SAFETY_ENDPOINT not set; G1 allows all input (dev)")
        else:
            logger.error(
                "AZURE_CONTENT_SAFETY_ENDPOINT not set; G1 fails closed and refuses free-text runs"
            )
        from app.campaign_library.ports import CosmosCampaignLibraryRepository
        from app.campaign_library.search import AzureCampaignSearchIndex

        mcp_signer = None
        mcp_public_keys = None
        if settings.mcp_signer_key_id:
            from app.mcp_client.token_issuer import KeyVaultPublicKeys, KeyVaultSigner

            mcp_signer = KeyVaultSigner(settings.mcp_signer_key_id)
            mcp_public_keys = KeyVaultPublicKeys(settings.mcp_signer_key_id)
        else:
            logger.warning("MCP_SIGNER_KEY_ID not set; the workflow uses in-process tools only")
        image_usage = CosmosUsageRepository(db["usage_ledger"])
        playbook, playbook_ask = None, None
        try:
            from app.rules.playbook import build_ask_service, build_playbook

            playbook = build_playbook(settings, prompt_shield=prompt_shield, usage=image_usage)
            playbook_ask = build_ask_service(settings, playbook, gate, image_usage)
        except Exception as exc:  # noqa: BLE001 - guidance is advisory; enforcement stays on
            logger.warning("UMKM playbook not wired: %s", type(exc).__name__)
        campaign_agents = None
        if settings.azure_ai_project_endpoint or (keys and settings.azure_openai_endpoint):
            campaign_agents = build_agents(settings)
        else:
            logger.warning("AZURE_AI_PROJECT_ENDPOINT not set; the campaign run kind is disabled")
        from app.guardian.clients.vision_embed import VisionEmbedClient
        from app.guardian.clients.vision_read import VisionReadClient
        from app.guardian.evidence import AzureEvidenceStore
        from app.guardian.repository import CosmosGuardianRepository
        from app.health.sources import CosmosHealthSources

        candidate_storage = AzureCandidateStorage(settings)
        guardian_read = guardian_embed = None
        if settings.azure_vision_endpoint:
            vision_credential = cognitive_credential(settings, "vision")
            guardian_read = VisionReadClient(settings.azure_vision_endpoint, vision_credential)
            guardian_embed = VisionEmbedClient.create(
                settings.azure_vision_endpoint, vision_credential
            )
        else:
            logger.warning("AZURE_VISION_ENDPOINT not set; Guardian OCR and embeddings disabled")
        return cls(
            settings=settings,
            tenants=CosmosTenantRepository(db["tenants"]),
            users=CosmosUserRepository(db["users"]),
            run_repo=CosmosRunRepository(db["runs"]),
            event_repo=CosmosEventRepository(db["events"]),
            ledger_repo=CosmosLedgerRepository(db["usage_ledger"]),
            audit_repo=CosmosAuditRepository(db["audit"]),
            caller_verifier=EntraCallerVerifier(settings),
            gate=gate,
            closer=db,
            library_repo=CosmosLibraryRepository(db["assets"]),
            library_blobs=BlobLibraryStore(settings),
            library_search=AzureLibrarySearchIndex(settings),
            library_ai=build_ai_clients(settings),
            brand_repo=CosmosBrandRepository(db["brands"]),
            brand_blobs=AzureBrandBlobStore(settings),
            brand_model=build_brand_model(settings),
            image_generations=CosmosGenerationRepository(db["runs"]),
            image_usage=image_usage,
            image_blobs=AzureImageBlobStore(settings),
            image_registry_options=(
                {"api_key_for": lambda endpoint: key_for_endpoint(settings, endpoint)}
                if keys
                else {}
            ),
            content_safety=content_safety,
            campaign_repo=CosmosCampaignRepository(db["runs"], db["brands"]),
            campaign_storage=candidate_storage,
            composer_storage=AzureComposerStorage(settings),
            campaign_agents=campaign_agents,
            prompt_shield=prompt_shield,
            campaign_library_repo=CosmosCampaignLibraryRepository(db["runs"], db["assets"]),
            campaign_search=AzureCampaignSearchIndex(settings),
            mcp_signer=mcp_signer,
            mcp_public_keys=mcp_public_keys,
            guardian_repo=CosmosGuardianRepository(db["runs"], db["brands"]),
            guardian_evidence=AzureEvidenceStore(settings, candidate_storage),
            guardian_read=guardian_read,
            guardian_embed=guardian_embed,
            rules_store=PackStore(CosmosPackRepository(db["rules_packs"])),
            playbook=playbook,
            playbook_ask=playbook_ask,
            planner_repo=CosmosPlannerRepository(db["runs"], db["tenants"]),
            approval_repo=CosmosApprovalRepository(db["approvals"]),
            eval_platform_store=CosmosDocStore(db["tenants"], "_platform", hierarchical=False),
            eval_results_store=CosmosDocStore(
                db["runs"], settings.eval_tenant_id, hierarchical=True
            ),
            eval_blobs=AzureEvalBlobStore(settings),
            health_sources=CosmosHealthSources(
                db["runs"], db["usage_ledger"], db["audit"], db["brands"], db["tenants"]
            ),
        )

    async def close(self) -> None:
        if self.planner is not None:
            await self.planner.stop()
        if self.eval_scheduler is not None:
            await self.eval_scheduler.stop()
        if self.eval is not None:
            await self.eval.shutdown()
        if self.library_reconciler is not None:
            await self.library_reconciler.stop()
        if self.brand_reconciler is not None:
            await self.brand_reconciler.stop()
        await self.runs.shutdown()
        if getattr(self, "approval", None) is not None and self.approval.service is not None:
            await self.approval.service.shutdown()
        if self.images is not None:
            await self.images.registry.close()
        clients: list[Any] = [
            self.library_blobs,
            self.library_search,
            self.brand_blobs,
            self.image_blobs,
            self.content_safety,
            self.campaign_storage,
            self.composer_storage,
            self.prompt_shield,
            self.campaign_search,
            self.mcp_client,
            self.mcp_signer,
            self.eval_blobs,
            getattr(self.gate, "client", None),
            getattr(self.campaign_agents, "chat", None),
            self.playbook,
            self.playbook_ask,
        ]
        if self.library_ai is not None:
            clients.extend(vars(self.library_ai).values())
        for client in clients:
            closer = getattr(client, "close", None)
            if closer is None:
                continue
            try:
                result = closer()
                if inspect.isawaitable(result):
                    await result
            except Exception:  # noqa: BLE001 - best effort on shutdown
                logger.warning("closing %s failed", type(client).__name__)
        if self.closer is not None:
            await self.closer.close()
