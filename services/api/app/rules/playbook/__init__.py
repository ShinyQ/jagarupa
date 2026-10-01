"""UMKM playbook on Foundry IQ (feature 008, US8): cited guidance for findings and the
"Tanya aturan" ask service.

Factories for the composition root (`app/services.py`):

- `build_playbook(settings, *, prompt_shield=None, audit=None, usage=None) -> PlaybookRetriever |
  None`: None when `PLAYBOOK_ENABLED=false` or `AZURE_SEARCH_ENDPOINT` /
  `AZURE_STORAGE_BLOB_ENDPOINT` are missing; callers then use `PlaybookGuidance.disabled()`.
- `build_ask_service(settings, retriever, input_gate, usage, *, agent=None, composer=None) ->
  AskService | None`: None when `PLAYBOOK_ENABLED=false` or neither the agent project
  (`AZURE_AI_PROJECT_ENDPOINT`) nor a retriever is available.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from app.rules.playbook.models import (
    PlaybookCitation,
    PlaybookGuidance,
    PlaybookGuidanceItem,
    PlaybookUnavailable,
    RetrievalResult,
)
from app.rules.playbook.retriever import PlaybookRetriever

if TYPE_CHECKING:
    from app.core.config import Settings
    from app.guardrails.input_gate import InputGate
    from app.rules.playbook.ask.service import AskService

logger = logging.getLogger(__name__)

__all__ = [
    "PlaybookCitation",
    "PlaybookGuidance",
    "PlaybookGuidanceItem",
    "PlaybookRetriever",
    "PlaybookUnavailable",
    "RetrievalResult",
    "build_ask_service",
    "build_playbook",
]


KEYS_MODE_OFF = (
    "UMKM playbook off: JR_AUTH_MODE=keys (Foundry Agent Service and Foundry IQ need Entra ID,"
    " issue #30)"
)


def build_playbook(
    settings: Settings,
    *,
    prompt_shield: Any = None,
    audit: Any = None,
    usage: Any = None,
    kb_client: Any = None,
    manifest_reader: Any = None,
) -> PlaybookRetriever | None:
    from app.guardrails.tool_output import ContentSafetyPromptShield, ToolOutputGuard
    from app.rules.playbook.manifest import BlobManifestReader, ManifestCache
    from app.rules.playbook.retriever import AzureKnowledgeBaseClient

    if not settings.playbook_enabled:
        return None
    if settings.keys_mode:
        logger.warning(KEYS_MODE_OFF)
        return None
    if kb_client is None:
        if not settings.azure_search_endpoint:
            logger.warning("AZURE_SEARCH_ENDPOINT not set; playbook guidance disabled")
            return None
        kb_client = AzureKnowledgeBaseClient(
            settings.azure_search_endpoint, settings.playbook_kb_name
        )
    if manifest_reader is None:
        if not settings.azure_storage_blob_endpoint:
            logger.warning("AZURE_STORAGE_BLOB_ENDPOINT not set; playbook guidance disabled")
            return None
        manifest_reader = BlobManifestReader(
            settings.azure_storage_blob_endpoint,
            settings.playbook_container,
            settings.playbook_manifest_blob,
        )
    if prompt_shield is None and settings.azure_content_safety_endpoint:
        prompt_shield = ContentSafetyPromptShield(settings.azure_content_safety_endpoint)
    if prompt_shield is None:
        logger.warning("No Prompt Shields endpoint: G3 drops every playbook passage (fail closed)")
    return PlaybookRetriever(
        kb_client,
        ManifestCache(manifest_reader),
        ToolOutputGuard(prompt_shield, audit),
        enabled=True,
        knowledge_base=settings.playbook_kb_name,
        timeout=settings.playbook_timeout_seconds,
        usage=usage,
    )


def build_ask_service(
    settings: Settings,
    retriever: PlaybookRetriever | None,
    input_gate: InputGate,
    usage: Any,
    *,
    agent: Any = None,
    composer: Any = None,
    limiter: Any = None,
) -> AskService | None:
    from app.rules.playbook.ask.direct import ChatDirectComposer
    from app.rules.playbook.ask.service import AskService, FoundryPlaybookAgent

    if not settings.playbook_enabled or settings.keys_mode:
        return None
    if agent is None and composer is None and settings.azure_ai_project_endpoint:
        from azure.ai.projects.aio import AIProjectClient

        from app.core.azure_auth import default_credential

        project = AIProjectClient(
            endpoint=settings.azure_ai_project_endpoint, credential=default_credential()
        )
        client = project.get_openai_client()
        agent = FoundryPlaybookAgent(
            client, settings.playbook_agent_name, settings.playbook_agent_model
        )
        composer = ChatDirectComposer(
            client, settings.aoai_deployment_chat, settings.chat_reasoning_effort
        )
    if agent is None and retriever is None:
        logger.warning("Playbook ask disabled: no agent project and no knowledge base")
        return None
    return AskService(
        retriever=retriever,
        gate=input_gate,
        usage=usage,
        agent=agent,
        composer=composer,
        limiter=limiter,
        timeout=settings.playbook_ask_timeout_seconds,
        gate_timeout=settings.g1_timeout_seconds,
        knowledge_base=settings.playbook_kb_name,
    )
