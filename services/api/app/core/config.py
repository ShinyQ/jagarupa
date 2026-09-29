import logging
from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)


class Settings(BaseSettings):
    """
    Application settings loaded from environment variables / .env file.

    Required in production:
        CORS_ORIGINS  — comma-separated list of allowed origins
        APP_ENV       — must be "production"

    Optional (defaults shown):
        APP_PORT      — 8000
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_port: int = 8000
    cors_origins: str = "http://localhost:3000"

    # AI Provider Configuration
    default_provider: str = "azure-foundry"
    default_model: str = "model-router"
    # Reasoning effort for reasoning models (e.g. gpt-6-luna / gpt-6-sol) on the
    # OpenAI-compatible providers. Sent as ``reasoning={"effort": ...}``. Leave
    # unset for non-reasoning deployments such as ``model-router``.
    model_reasoning_effort: Literal["minimal", "low", "medium", "high"] | None = None

    # Blended $/1K tokens used to estimate cost in logs & analytics. Leave 0 to
    # report cost as 0 (honest default when you have no pricing configured).
    usage_cost_per_1k_tokens: float = 0.0

    # Azure Foundry
    azure_foundry_endpoint: str | None = None
    azure_foundry_api_key: str | None = None

    # Azure OpenAI
    azure_openai_endpoint: str | None = None
    azure_openai_api_key: str | None = None
    azure_openai_model: str | None = None

    # Standard OpenAI
    openai_api_key: str | None = None
    openai_model: str | None = None

    # Anthropic
    anthropic_api_key: str | None = None
    anthropic_model: str | None = None

    # Amazon Bedrock
    bedrock_region: str | None = None
    bedrock_access_key: str | None = None
    bedrock_secret_key: str | None = None
    bedrock_session_token: str | None = None
    bedrock_model: str | None = None

    # Agent Configuration
    agent_system_prompt: str = (
        "You are a helpful AI assistant. Answer questions accurately and concisely. "
        "When you need external information, use the available tools."
    )

    # Multi-agent YAML configuration
    agents_dir: str = "./agents"
    default_agent: str = "default"

    # Runtime flags
    # When true, Cosmos persistence is bypassed and chat/thread data remains local-only.
    skip_database: bool = False

    # Multimodal attachments
    multimodal_enabled: bool = True
    max_attachment_size_mb: int = 10
    allowed_mime_types: str = (
        "image/png,image/jpeg,image/webp,image/gif,application/pdf"
    )

    # Thread-scoped Foundry file search
    file_search_enabled: bool = False
    azure_ai_foundry_project_endpoint: str | None = None
    azure_ai_foundry_model_deployment_name: str | None = None
    azure_ai_foundry_auth: str = "api-key"
    azure_ai_foundry_api_key: str | None = None
    file_search_vector_store_ttl_days: int = 7
    max_thread_file_items: int = 3
    file_search_allowed_mime_types: str = (
        "application/pdf,"
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document,"
        "application/vnd.ms-powerpoint,"
        "text/plain,text/markdown"
    )

    # Cosmos DB (chat history + thread metadata)
    cosmos_db_url: str | None = None
    cosmos_db_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("cosmos_db_key", "cosmos_db_primary_key"),
    )
    cosmos_db_database: str = Field(
        default="ai-me-chat",
        validation_alias=AliasChoices("cosmos_db_database", "cosmos_db_database_name"),
    )
    cosmos_chat_container: str = Field(
        default="chat_history",
        validation_alias=AliasChoices("cosmos_chat_container", "cosmos_db_container_name"),
    )
    cosmos_threads_container: str = "thread_metadata"
    cosmos_thread_files_container: str = "thread_file_resources"
    cosmos_agents_container: str = "agent_definitions"
    cosmos_usage_container: str = "chat_usage"
    cosmos_users_container: str = "user_directory"
    cosmos_partition_key_path: str = Field(
        default="/conversationId",
        validation_alias=AliasChoices("cosmos_partition_key_path", "partition_key_path"),
    )

    @field_validator("model_reasoning_effort", mode="before")
    @classmethod
    def _blank_reasoning_effort_is_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def allowed_mime_type_list(self) -> list[str]:
        return [m.strip() for m in self.allowed_mime_types.split(",") if m.strip()]

    @property
    def max_attachment_size_bytes(self) -> int:
        return self.max_attachment_size_mb * 1024 * 1024

    @property
    def file_search_allowed_mime_type_list(self) -> list[str]:
        return [m.strip() for m in self.file_search_allowed_mime_types.split(",") if m.strip()]

    @property
    def file_search_is_configured(self) -> bool:
        if not self.file_search_enabled:
            return False
        if not self.azure_ai_foundry_project_endpoint:
            return False
        if not self.azure_ai_foundry_model_deployment_name:
            return False
        if self.azure_ai_foundry_auth == "managed-identity":
            return True
        return bool(self.azure_ai_foundry_api_key)

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @model_validator(mode="after")
    def _validate_production_settings(self) -> "Settings":
        if self.is_production and self.cors_origins == "http://localhost:3000":
            raise ValueError(
                "CORS_ORIGINS is still set to localhost default in production. "
                "Set it to your actual frontend origin(s)."
            )
        if not self.is_production and self.cors_origins == "http://localhost:3000":
            logger.warning(
                "CORS_ORIGINS is using the default localhost value. "
                "Set CORS_ORIGINS in .env for non-local environments."
            )
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
