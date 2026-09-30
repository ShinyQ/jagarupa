"""Environment settings for the MCP server (names in contracts/app-settings.md)."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


def _split(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Comma list so a rotation window can accept `new,old` (research R8).
    mcp_api_keys: str = ""
    mcp_require_api_key: bool = True
    mcp_allowed_hosts: str = ""
    applicationinsights_connection_string: str = ""
    otel_service_name: str = "jr-mcp"

    @property
    def api_keys(self) -> list[str]:
        return _split(self.mcp_api_keys)

    @property
    def allowed_hosts(self) -> list[str]:
        return _split(self.mcp_allowed_hosts)


@lru_cache
def get_settings() -> Settings:
    return Settings()
