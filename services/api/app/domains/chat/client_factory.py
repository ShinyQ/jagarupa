from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from agent_framework import BaseChatClient

if TYPE_CHECKING:
    from app.core.config import Settings

logger = logging.getLogger(__name__)

# Providers backed by OpenAIChatClient (Responses API) that accept ``reasoning``.
REASONING_PROVIDERS = frozenset({"azure-foundry", "azure-openai", "openai"})


def reasoning_options(settings: Settings, provider: str | None = None) -> dict[str, Any]:
    """Default chat options carrying the configured reasoning effort, if any."""
    provider = provider or settings.default_provider
    effort = settings.model_reasoning_effort
    if not effort or provider not in REASONING_PROVIDERS:
        return {}
    return {"reasoning": {"effort": effort}}


def apply_reasoning_options(agent: Any, settings: Settings, provider: str | None = None) -> None:
    """Merge the reasoning effort into an agent's default options (spec values win)."""
    options = reasoning_options(settings, provider)
    if not options:
        return
    defaults = getattr(agent, "default_options", None)
    if isinstance(defaults, dict) and not defaults.get("reasoning"):
        defaults.update(options)


def create_chat_client(
    settings: Settings,
    *,
    provider: str | None = None,
    model: str | None = None,
) -> BaseChatClient:
    """Create an Agent Framework chat client based on provider configuration."""
    provider = provider or settings.default_provider
    model = model or settings.default_model

    factories = {
        "azure-foundry": _create_azure_foundry_client,
        "azure-openai": _create_azure_openai_client,
        "openai": _create_openai_client,
        "anthropic": _create_anthropic_client,
        "bedrock": _create_bedrock_client,
    }

    factory = factories.get(provider)
    if not factory:
        raise ValueError(
            f"Unsupported provider: {provider}. "
            f"Choose from: {', '.join(factories)}"
        )

    return factory(settings, model)


def _create_azure_foundry_client(settings: Settings, model: str) -> BaseChatClient:
    """Create a client for Azure Foundry.

    Uses OpenAIChatClient with the Foundry endpoint as base_url for
    OpenAI-compatible Cognitive Services endpoints.
    """
    from agent_framework.openai import OpenAIChatClient

    endpoint = settings.azure_foundry_endpoint
    api_key = settings.azure_foundry_api_key

    if not endpoint or not api_key:
        raise ValueError(
            "AZURE_FOUNDRY_ENDPOINT and AZURE_FOUNDRY_API_KEY are required "
            "when using azure-foundry provider."
        )

    # Cognitive Services endpoints use /openai/v1 path
    base_url = endpoint.rstrip("/")
    if "cognitiveservices.azure.com" in base_url:
        base_url = f"{base_url}/openai/v1"

    logger.info("Creating Azure Foundry client: endpoint=%s model=%s", endpoint, model)

    return OpenAIChatClient(
        model=model,
        api_key=api_key,
        base_url=base_url,
    )


def _create_azure_openai_client(settings: Settings, model: str) -> BaseChatClient:
    from agent_framework.openai import OpenAIChatClient

    endpoint = settings.azure_openai_endpoint
    api_key = settings.azure_openai_api_key
    model = settings.azure_openai_model or model

    if not endpoint:
        raise ValueError(
            "AZURE_OPENAI_ENDPOINT is required when using azure-openai provider."
        )

    if api_key:
        logger.info("Creating Azure OpenAI client: endpoint=%s model=%s", endpoint, model)
        return OpenAIChatClient(model=model, api_key=api_key, azure_endpoint=endpoint)

    # No key → Managed Identity (AAD). Requires the "Cognitive Services OpenAI
    # User" role on the app's identity.
    from azure.identity import DefaultAzureCredential

    logger.info(
        "Creating Azure OpenAI client with Managed Identity: endpoint=%s model=%s",
        endpoint,
        model,
    )
    return OpenAIChatClient(
        model=model,
        credential=DefaultAzureCredential(),
        azure_endpoint=endpoint,
    )


def _create_openai_client(settings: Settings, model: str) -> BaseChatClient:
    from agent_framework.openai import OpenAIChatClient

    api_key = settings.openai_api_key
    model = settings.openai_model or model

    if not api_key:
        raise ValueError("OPENAI_API_KEY is required when using openai provider.")

    logger.info("Creating OpenAI client: model=%s", model)

    return OpenAIChatClient(
        model=model,
        api_key=api_key,
    )


def _create_anthropic_client(settings: Settings, model: str) -> BaseChatClient:
    from agent_framework.anthropic import AnthropicClient

    api_key = settings.anthropic_api_key
    model = settings.anthropic_model or model

    if not api_key:
        raise ValueError("ANTHROPIC_API_KEY is required when using anthropic provider.")

    logger.info("Creating Anthropic client: model=%s", model)

    return AnthropicClient(
        model=model,
        api_key=api_key,
    )


def _create_bedrock_client(settings: Settings, model: str) -> BaseChatClient:
    from agent_framework.amazon import BedrockChatClient

    region = settings.bedrock_region or "us-east-1"
    model = settings.bedrock_model or model

    logger.info("Creating Bedrock client: region=%s model=%s", region, model)

    return BedrockChatClient(
        model=model,
        region=region,
        access_key=settings.bedrock_access_key,
        secret_key=settings.bedrock_secret_key,
        session_token=settings.bedrock_session_token,
    )
