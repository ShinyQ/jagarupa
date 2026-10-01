"""The one credential factory of the api (JR_AUTH_MODE, constitution XI v2.2.0, issue #30).

`identity` (default): every Azure client gets `DefaultAzureCredential` (the api managed identity
in Azure, `az login` locally), exactly as before this module existed.

`keys` (dev only, while the Owner RBAC grant is pending): Foundry and Azure OpenAI, Content
Safety, Vision, AI Search and Blob use account keys that arrive as Container App secrets (or a
gitignored `.env` locally). Cosmos DB and Key Vault always stay Entra ID: Cosmos SQL roles and Key
Vault access policies work without ARM role assignments. Keys are never logged or returned.

Callers ask for a credential by data plane, never build `DefaultAzureCredential` themselves:

- `default_credential()`: Entra ID only (Cosmos, Key Vault, Log Analytics, caller tokens).
- `cognitive_credential(settings, account)`: `ApiKey` or Entra for Foundry (`ai`) and Vision.
- `search_credential(settings)`: `ApiKey` (admin key) or Entra for AI Search.
- `blob_credential(settings)`: shared key credential or Entra for Blob Storage.
- `auth_headers(credential)`: REST headers for either kind of credential.
- `openai_auth(settings)`: kwargs for `AsyncAzureOpenAI` / `AsyncOpenAI`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Literal
from urllib.parse import urlparse

from azure.core.credentials import AzureKeyCredential

if TYPE_CHECKING:
    from pydantic import SecretStr

    from app.core.config import Settings

COGNITIVE_SCOPE = "https://cognitiveservices.azure.com/.default"
SEARCH_SCOPE = "https://search.azure.com/.default"

Account = Literal["ai", "vision"]


class KeysModeError(RuntimeError):
    """A data plane has no key while JR_AUTH_MODE=keys (the message names the setting only)."""


class ApiKey(AzureKeyCredential):
    """An account key that also closes like an async credential (no-op), so every call site can
    keep `await credential.close()`. `repr()` never shows the key."""

    async def close(self) -> None:
        return None

    async def __aenter__(self) -> ApiKey:
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    def __repr__(self) -> str:
        return "ApiKey(***)"


def _settings(settings: Settings | None) -> Settings:
    if settings is not None:
        return settings
    from app.core.config import get_settings

    return get_settings()


def keys_mode(settings: Settings | None = None) -> bool:
    return _settings(settings).keys_mode


def default_credential() -> Any:
    """Entra ID credential (aio). The only credential Cosmos DB and Key Vault ever get."""
    from azure.identity.aio import DefaultAzureCredential

    return DefaultAzureCredential()


def _secret(value: SecretStr | None, name: str) -> str:
    raw = value.get_secret_value().strip() if value is not None else ""
    if not raw:
        raise KeysModeError(f"JR_AUTH_MODE=keys but {name} is not set")
    return raw


def cognitive_key(settings: Settings, account: Account = "ai") -> str:
    if account == "vision":
        return _secret(settings.azure_vision_api_key, "AZURE_VISION_API_KEY")
    return _secret(settings.azure_ai_api_key, "AZURE_AI_API_KEY")


def cognitive_credential(settings: Settings | None = None, account: Account = "ai") -> Any:
    """Foundry account (`ai`: chat, judge, embed, Content Safety, gpt-image, FLUX) or Vision."""
    s = _settings(settings)
    if s.keys_mode:
        return ApiKey(cognitive_key(s, account))
    return default_credential()


def search_credential(settings: Settings | None = None) -> Any:
    s = _settings(settings)
    if s.keys_mode:
        return ApiKey(_secret(s.azure_search_api_key, "AZURE_SEARCH_API_KEY"))
    return default_credential()


def storage_account_key(settings: Settings) -> str:
    return _secret(settings.azure_storage_account_key, "AZURE_STORAGE_ACCOUNT_KEY")


def blob_credential(settings: Settings | None = None) -> Any:
    """Shared key (`{"account_name", "account_key"}`) in keys mode, else Entra ID."""
    s = _settings(settings)
    if s.keys_mode:
        from app.library.storage import account_name_from

        return {"account_name": account_name_from(s), "account_key": storage_account_key(s)}
    return default_credential()


async def close_credential(credential: Any) -> None:
    close = getattr(credential, "close", None)
    if callable(close):
        await close()


async def auth_headers(credential: Any, scope: str = COGNITIVE_SCOPE) -> dict[str, str]:
    """REST auth headers. Keys go in `api-key` (OpenAI, Search, Foundry model routes) and
    `Ocp-Apim-Subscription-Key` (Content Safety, Vision); Entra tokens go in `Authorization`."""
    if isinstance(credential, AzureKeyCredential):
        return {"api-key": credential.key, "Ocp-Apim-Subscription-Key": credential.key}
    token = await credential.get_token(scope)
    return {"Authorization": f"Bearer {token.token}"}


def openai_auth(settings: Settings | None = None) -> dict[str, Any]:
    """Auth kwargs for `AsyncAzureOpenAI(azure_endpoint=...)` on the Foundry account."""
    s = _settings(settings)
    if s.keys_mode:
        return {"api_key": cognitive_key(s, "ai")}
    from azure.identity.aio import get_bearer_token_provider

    provider = get_bearer_token_provider(default_credential(), COGNITIVE_SCOPE)
    return {"azure_ad_token_provider": provider}


def _host_label(url: str) -> str:
    return (urlparse(url).hostname or "").split(".")[0].lower()


def key_for_endpoint(settings: Settings, endpoint: str) -> str | None:
    """Key for an image engine endpoint in keys mode (the Vision account hosts MAI, the Foundry
    account hosts the rest); None in identity mode."""
    if not settings.keys_mode:
        return None
    vision = _host_label(settings.azure_vision_endpoint)
    if vision and _host_label(endpoint) == vision:
        return cognitive_key(settings, "vision")
    return cognitive_key(settings, "ai")
