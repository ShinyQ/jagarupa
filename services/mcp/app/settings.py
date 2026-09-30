"""Environment settings for the MCP server (names in docs/deployment/00-conventions.md)."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


def _split(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Workflow keys: comma list so a rotation window can accept `new,old` (research R8).
    mcp_api_keys: str = ""
    mcp_require_api_key: bool = True
    mcp_allowed_hosts: str = ""
    # Tenant ids whose connection key lives in Key Vault secret `mcp-key-<tenantId>` (research R4).
    mcp_tenant_key_secrets: str = ""
    # Versionless Key Vault key id of the tenant context signer (research R3).
    mcp_signer_key_id: str = ""
    azure_key_vault_endpoint: str = ""
    internal_api_url: str = ""
    api_audience: str = ""
    azure_client_id: str = ""
    # Empty means: repo `contracts/mcp` locally, `/app/contracts/mcp` in the image.
    mcp_contracts_dir: str = ""
    mcp_config_dir: str = ""
    applicationinsights_connection_string: str = ""
    otel_service_name: str = "jr-mcp"

    @property
    def api_keys(self) -> list[str]:
        return _split(self.mcp_api_keys)

    @property
    def allowed_hosts(self) -> list[str]:
        return _split(self.mcp_allowed_hosts)

    @property
    def tenant_key_tenants(self) -> list[str]:
        return _split(self.mcp_tenant_key_secrets)


@lru_cache
def get_settings() -> Settings:
    return Settings()
