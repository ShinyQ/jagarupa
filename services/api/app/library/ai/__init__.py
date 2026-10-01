"""Production AI adapters of the library ingest pipeline (keyless unless JR_AUTH_MODE=keys).

`build_ai_clients(settings)` wires Content Safety, the `chat` verbalizer (fallback
`chat-fallback`), Vision image vectors, `embed` text vectors and the rembg segmenter behind the
`app.library.ports` protocols. SDK imports are lazy so importing the package stays cheap.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.library.ai.limits import configure_model_calls, model_slot
from app.library.ports import AiClients

if TYPE_CHECKING:
    from app.core.config import Settings
    from app.library.config import LibraryConfig

COGNITIVE_SCOPE = "https://cognitiveservices.azure.com/.default"

__all__ = ["build_ai_clients", "configure_model_calls", "model_slot"]


def build_ai_clients(settings: Settings, config: LibraryConfig | None = None) -> AiClients:
    from openai import AsyncAzureOpenAI

    from app.core.azure_auth import cognitive_credential, default_credential, openai_auth
    from app.guardrails.image_safety import ContentSafetyScreen
    from app.library.ai.embed import AoaiTextEmbedder
    from app.library.ai.segmenter import get_segmenter
    from app.library.ai.verbalizer import AoaiVerbalizer
    from app.library.ai.vision import VisionImageEmbedder
    from app.library.config import load_library_config

    config = config or load_library_config(str(settings.library_config_path))
    configure_model_calls(config.concurrency.modelCalls)
    if not settings.azure_openai_endpoint:
        raise RuntimeError("AZURE_OPENAI_ENDPOINT is not configured")

    if settings.keys_mode:
        safety_credential = cognitive_credential(settings, "ai")
        vision_credential = cognitive_credential(settings, "vision")
        auth = openai_auth(settings)
    else:
        from azure.identity.aio import get_bearer_token_provider

        credential = default_credential()
        safety_credential = vision_credential = credential
        auth = {"azure_ad_token_provider": get_bearer_token_provider(credential, COGNITIVE_SCOPE)}
    aoai = AsyncAzureOpenAI(
        azure_endpoint=settings.azure_openai_endpoint,
        api_version=settings.azure_openai_api_version,
        **auth,
        max_retries=0,
        timeout=120.0,
    )
    return AiClients(
        safety=ContentSafetyScreen(
            settings.azure_content_safety_endpoint, safety_credential, slot=model_slot
        ),
        verbalizer=AoaiVerbalizer(
            aoai,
            deployment=settings.aoai_deployment_chat,
            effort=settings.chat_reasoning_effort,
            fallback_deployment=settings.aoai_deployment_chat_fallback,
            fallback_effort=settings.fallback_reasoning_effort,
        ),
        image_embedder=VisionImageEmbedder(settings.azure_vision_endpoint, vision_credential),
        text_embedder=AoaiTextEmbedder(aoai, settings.aoai_deployment_embed),
        segmenter=get_segmenter(
            settings.segmenter_model or config.segmenter.model,
            workers=config.concurrency.segmenterWorkers,
            inference_long_edge=config.cutout.inferenceLongEdge,
            home=settings.u2net_home,
        ),
    )
