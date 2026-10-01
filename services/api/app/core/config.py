"""JagaRupa api settings.

Names follow `docs/deployment/00-conventions.md`. There is no mock or database-less mode
(constitution XIII): `require_runtime()` fails fast when Azure settings are missing. The only
relaxation is `JR_EXPORT_OPENAPI=1`, used to generate the OpenAPI snapshot without cloud access.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

SERVICE_ROOT = Path(__file__).resolve().parents[2]

DEMO_TENANT_ID = "t-umkm-busari"
DEMO_USER_ID = "u-demo"

CHAT_EFFORTS = {"low", "medium", "high", "xhigh"}
SOL_EFFORTS = {"low", "medium", "high"}
FORBIDDEN_MODEL = "gpt-6-astra"
AUTH_MODES = {"identity", "keys"}
KEYS_MODE_ENVS = {"dev", "development", "local"}


def _csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore", populate_by_name=True
    )

    app_env: str = "development"
    app_version: str = "0.1.0"
    export_openapi: bool = Field(default=False, alias="JR_EXPORT_OPENAPI")

    # Cosmos DB (keyless, managed identity)
    azure_cosmos_endpoint: str = ""
    azure_cosmos_database: str = "jr"
    cosmos_container_tenants: str = "tenants"
    cosmos_container_users: str = "users"
    cosmos_container_runs: str = "runs"
    cosmos_container_events: str = "events"
    cosmos_container_usage_ledger: str = "usage_ledger"
    cosmos_container_audit: str = "audit"

    # Blob Storage (keyless)
    azure_storage_blob_endpoint: str = ""

    # Data-plane auth mode (constitution XI, v2.2.0 dev-only exception, issue #30). `identity`
    # (default) is keyless everywhere. `keys` is allowed only for APP_ENV dev, development or
    # local while the Owner RBAC grant is pending: Foundry, Vision, Content Safety, Search and
    # Blob use the keys below (Container App secrets or a gitignored .env); Cosmos and Key Vault
    # stay Entra ID. Keys are SecretStr so they never show up in logs or reprs.
    jr_auth_mode: str = Field(default="identity", alias="JR_AUTH_MODE")
    azure_ai_api_key: SecretStr | None = None
    azure_vision_api_key: SecretStr | None = None
    azure_search_api_key: SecretStr | None = None
    azure_storage_account_key: SecretStr | None = None

    # Web caller trust (research R1)
    azure_tenant_id: str = ""
    api_audience: str = ""
    api_trusted_caller_oids: str = ""

    # Sign-in and tenancy
    seller_allowlist: str = ""
    demo_login_enabled: bool = True
    # Seeded email + password accounts (constitution v2.1.0, 001 FR-005a). None = on only when
    # APP_ENV is development, dev or local; deployed dev sets it explicitly, pilot leaves it off.
    password_login_enabled: bool | None = None

    # Image engines (constitution IX, feature 005). Engine ids follow the 002 engine list; the
    # catalog also accepts model-name aliases (for example `FLUX.2-pro`).
    image_models_enabled: str = "gpt-image-2,gpt-image-2.5-flare,flux-2-pro,mai-image-2.6-flash"
    image_model_default: str = "gpt-image-2"
    # The only engine allowlist (conventions, descope 2026-09-30); `*` = every enabled engine.
    image_models_allowed_umkm: str = "gpt-image-2,gpt-image-2.5-flare,flux-2-pro"
    image_model_fallback_order: str = (
        "gpt-image-2,gpt-image-2.5-flare,flux-2-pro,mai-image-2.6-flash"
    )
    image_allow_preview_models: bool = False
    image_auto_fallback: bool = True
    # JSON maps from 002 azd outputs (or `id=value,...`): engine -> deployment, endpoint, rpm.
    image_deployments: str = ""
    image_endpoints: str = ""
    image_rate_limits_rpm: str = ""
    content_safety_blocklists: str = "jr-id-terms,jr-brand-banned"

    # Text model deployments and reasoning effort ceilings (FR-061, research R16)
    aoai_deployment_chat: str = "chat"
    aoai_deployment_vision_judge: str = "vision-judge"
    aoai_deployment_chat_fallback: str = "chat-fallback"
    aoai_deployment_kb_model: str = "kb-model"
    aoai_deployment_embed: str = "embed"
    chat_reasoning_effort: str = "xhigh"
    judge_reasoning_effort: str = "high"
    fallback_reasoning_effort: str = "high"

    # Run lifecycle
    run_global_concurrency: int = Field(default=2, ge=1, le=32)
    run_stream_max_seconds: int = Field(default=200, ge=5, le=230)
    run_stream_ping_seconds: int = Field(default=15, ge=1, le=60)
    g1_timeout_seconds: float = Field(default=5.0, gt=0, le=30)

    # Smart Asset Library (feature 003); endpoints come from 002 provisioning outputs.
    azure_openai_endpoint: str = ""
    azure_openai_api_version: str = "2025-04-01-preview"
    azure_content_safety_endpoint: str = ""
    azure_vision_endpoint: str = ""
    azure_search_endpoint: str = ""
    azure_search_index: str = "assets-idx"
    azure_storage_account_name: str = ""
    cosmos_container_assets: str = "assets"
    cosmos_container_brands: str = "brands"
    cosmos_container_rules_packs: str = "rules_packs"
    cosmos_container_approvals: str = "approvals"
    brand_reconciler_enabled: bool = True
    segmenter_model: str = ""
    u2net_home: str = ""
    library_reconciler_enabled: bool = True

    # Campaign planner (feature 014): dispatcher cadence and platform-wide plan items in flight.
    # 0 keeps the defaults of config/planner.yaml; the dispatcher only runs when enabled.
    planner_tick_s: int = Field(default=0, ge=0, le=3600)
    planner_global_max_inflight: int = Field(default=0, ge=0, le=2)
    planner_dispatcher_enabled: bool = True

    # Campaign engine (feature 006): Foundry project for the agents (keyless), per-call timeout
    # before the `chat-fallback` deployment is tried (research R10).
    azure_ai_project_endpoint: str = ""
    campaign_agent_timeout_seconds: float = Field(default=60.0, gt=0, le=300)

    # Campaign library and MCP (feature 011). The api calls the MCP server with the workflow key
    # and a tenant context token signed by the Key Vault key (MCP_SIGNER_KEY_ID, versionless id);
    # only API_TOOL_CALLER_OIDS (id-jr-mcp) may call /internal/v1/tools/*.
    mcp_server_url: str = ""
    mcp_api_key: str = ""
    mcp_signer_key_id: str = ""
    mcp_client_enabled: bool = True
    mcp_call_timeout_seconds: float = Field(default=10.0, gt=0, le=30)
    api_tool_caller_oids: str = ""
    campaign_art_director_mcp_tools: bool = False
    campaign_library_config_path: Path = SERVICE_ROOT / "config" / "campaign_library.yaml"
    # Brand Guardian (feature 007): first-pass deployment (`chat`, Luna at CHAT_REASONING_EFFORT),
    # borderline margin fallback when the calibration file has none, calibration file override and
    # the bounded CPU pool for code checks (shared with composite-back and rembg on 1 vCPU).
    guardian_first_pass_deployment: str = "chat"
    judge_borderline_margin: int = Field(default=8, ge=0, le=20)
    guardian_calibration_file: str = ""
    guardian_code_workers: int = Field(default=2, ge=1, le=8)
    # UMKM playbook (feature 008, FR-070 to FR-087): Foundry IQ knowledge base on the search
    # service above (AZURE_SEARCH_ENDPOINT) and the prompt agent created by postprovision step
    # 55-umkm-playbook. The KB name also accepts the 002 app setting AZURE_SEARCH_KNOWLEDGE_BASE.
    playbook_enabled: bool = True
    playbook_kb_name: str = Field(
        default="kb-umkm-playbook",
        validation_alias=AliasChoices(
            "PLAYBOOK_KB_NAME", "AZURE_SEARCH_KNOWLEDGE_BASE", "playbook_kb_name"
        ),
    )
    playbook_agent_name: str = "jr-playbook-agent"
    playbook_agent_model: str = "chat"
    playbook_container: str = "playbooks"
    playbook_manifest_blob: str = "umkm/manifest.json"
    playbook_timeout_seconds: float = Field(default=10.0, gt=0, le=60)
    playbook_ask_timeout_seconds: float = Field(default=90.0, gt=0, le=120)

    # Observability
    applicationinsights_connection_string: str = ""
    log_analytics_workspace_id: str = ""
    # Git SHA of the running api image (Dockerfile build arg); keys the post-deploy eval gate.
    code_version: str = ""

    # Evaluation (feature 016). The eval tenant comes only from this setting (never a request).
    eval_tenant_id: str = "t-jr-eval"
    eval_schedule_cron: str = "0 2 * * 1"
    eval_schedule_tz: str = "Asia/Jakarta"
    eval_max_image_calls: int = Field(default=180, ge=0, le=500)
    eval_max_usd: float = Field(default=10.0, ge=0, le=50)
    eval_max_duration_s: int = Field(default=10800, ge=60, le=21600)
    eval_foundry_enabled: bool = False
    eval_judge_deployment: str = "vision-judge"
    eval_sensitive_data: bool = False
    eval_gate_drill: bool = False
    eval_scheduler_enabled: bool = True
    eval_root: Path = SERVICE_ROOT / "evals"
    # Platform operators (013 allowlist, 016 guard): JagaRupa user ids (`u-...`), comma list.
    platform_ops_allowlist: Annotated[list[str], NoDecode] = Field(default_factory=list)

    # Configuration data
    platform_config_path: Path = SERVICE_ROOT / "config" / "platform.yaml"
    image_engines_path: Path = SERVICE_ROOT / "config" / "image_engines.yaml"
    image_pricing_path: Path = SERVICE_ROOT / "config" / "image_pricing.yaml"
    image_parity_path: Path = SERVICE_ROOT / "config" / "image_parity.yaml"
    image_probe_scenes_path: Path = SERVICE_ROOT / "config" / "image_probe_scenes.yaml"
    library_config_path: Path = SERVICE_ROOT / "config" / "library.yaml"
    campaign_profile_path: Path = SERVICE_ROOT / "config" / "campaign_profile.yaml"
    campaign_brief_catalog_path: Path = SERVICE_ROOT / "config" / "brief_catalog.yaml"
    # Brand health dashboard (feature 013): metric definitions, value model, operator budget.
    health_metrics_path: Path = SERVICE_ROOT / "config" / "health_metrics.yaml"
    value_model_path: Path = SERVICE_ROOT / "config" / "value_model.yaml"
    ops_budget_path: Path = SERVICE_ROOT / "config" / "ops_budget.yaml"

    @field_validator("platform_ops_allowlist", mode="before")
    @classmethod
    def _ops_allowlist(cls, value: object) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            return _csv(value)
        return [str(v).strip() for v in value if str(v).strip()]  # type: ignore[union-attr]

    @field_validator("eval_judge_deployment")
    @classmethod
    def _judge_deployment(cls, value: str) -> str:
        if value.strip() != "vision-judge":
            raise ValueError("EVAL_JUDGE_DEPLOYMENT must be vision-judge (016 FR-022)")
        return value.strip()

    @field_validator("chat_reasoning_effort")
    @classmethod
    def _chat_effort(cls, value: str) -> str:
        value = value.strip().lower()
        if value not in CHAT_EFFORTS:
            raise ValueError(
                f"CHAT_REASONING_EFFORT must be one of {sorted(CHAT_EFFORTS)}; 'max' is forbidden"
            )
        return value

    @field_validator("judge_reasoning_effort", "fallback_reasoning_effort")
    @classmethod
    def _sol_effort(cls, value: str) -> str:
        value = value.strip().lower()
        if value not in SOL_EFFORTS:
            raise ValueError(
                "JUDGE_REASONING_EFFORT and FALLBACK_REASONING_EFFORT must be at most 'high' "
                "(gpt-6-sol ceiling)"
            )
        return value

    @field_validator("playbook_agent_model")
    @classmethod
    def _playbook_model(cls, value: str) -> str:
        value = (value or "chat").strip()
        if value not in {"chat", "kb-model"}:
            raise ValueError("PLAYBOOK_AGENT_MODEL must be 'chat' or 'kb-model' (FR-080)")
        return value

    @model_validator(mode="after")
    def _auth_mode(self) -> Settings:
        mode = (self.jr_auth_mode or "identity").strip().lower()
        if mode not in AUTH_MODES:
            raise ValueError(f"JR_AUTH_MODE must be one of {sorted(AUTH_MODES)}")
        if mode == "keys" and self.app_env.strip().lower() not in KEYS_MODE_ENVS:
            raise ValueError(
                "JR_AUTH_MODE=keys is a dev-only exception (constitution XI); "
                f"APP_ENV must be one of {sorted(KEYS_MODE_ENVS)}"
            )
        self.jr_auth_mode = mode
        return self

    @property
    def keys_mode(self) -> bool:
        return self.jr_auth_mode == "keys"

    @model_validator(mode="after")
    def _no_astra(self) -> Settings:
        candidates = {
            "AOAI_DEPLOYMENT_CHAT": self.aoai_deployment_chat,
            "AOAI_DEPLOYMENT_VISION_JUDGE": self.aoai_deployment_vision_judge,
            "AOAI_DEPLOYMENT_CHAT_FALLBACK": self.aoai_deployment_chat_fallback,
            "AOAI_DEPLOYMENT_KB_MODEL": self.aoai_deployment_kb_model,
            "GUARDIAN_FIRST_PASS_DEPLOYMENT": self.guardian_first_pass_deployment,
            "IMAGE_DEPLOYMENTS": self.image_deployments,
            "EVAL_JUDGE_DEPLOYMENT": self.eval_judge_deployment,
        }
        for key, value in os.environ.items():
            if key.startswith(("AOAI_DEPLOYMENT_", "AOAI_MODEL_")):
                candidates[key] = value
        for key, value in candidates.items():
            if FORBIDDEN_MODEL in (value or "").lower():
                raise ValueError(f"{key} references {FORBIDDEN_MODEL}, which is not allowed")
        return self

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() in {"production", "prod"}

    @property
    def password_login_on(self) -> bool:
        if self.password_login_enabled is not None:
            return self.password_login_enabled
        return self.app_env.strip().lower() in {"development", "dev", "local"}

    @property
    def trusted_caller_oids(self) -> set[str]:
        return {oid.lower() for oid in _csv(self.api_trusted_caller_oids)}

    @property
    def tool_caller_oids(self) -> set[str]:
        return {oid.lower() for oid in _csv(self.api_tool_caller_oids)}

    @property
    def platform_ops_ids(self) -> set[str]:
        """Lower-cased allowlisted user ids; the only operator check every `/ops` guard uses."""
        raw = self.platform_ops_allowlist
        parts = _csv(raw) if isinstance(raw, str) else raw
        return {str(v).strip().lower() for v in parts if str(v).strip()}

    @property
    def api_audiences(self) -> list[str]:
        return _csv(self.api_audience)

    @property
    def enabled_image_models(self) -> list[str]:
        return _csv(self.image_models_enabled)

    @property
    def allowed_image_models_umkm(self) -> list[str]:
        return _csv(self.image_models_allowed_umkm)

    @property
    def content_safety_blocklist_names(self) -> list[str]:
        return _csv(self.content_safety_blocklists)

    def require_runtime(self) -> None:
        """Fail fast when settings needed to serve real traffic are missing (FR-060)."""
        if self.export_openapi:
            return
        missing = [
            name
            for name, value in {
                "AZURE_COSMOS_ENDPOINT": self.azure_cosmos_endpoint,
                "AZURE_TENANT_ID": self.azure_tenant_id,
                "API_AUDIENCE": self.api_audience,
                "API_TRUSTED_CALLER_OIDS": self.api_trusted_caller_oids,
            }.items()
            if not value
        ]
        if missing:
            raise RuntimeError(
                "Missing required settings: "
                + ", ".join(missing)
                + ". JagaRupa has no mock mode; fill services/api/.env from `azd env get-values`."
            )


@lru_cache
def get_settings() -> Settings:
    return Settings()
