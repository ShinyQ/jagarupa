from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.core.config import Settings

from .schemas import ChatRequest


def build_project_client(settings: Settings):
    try:
        from azure.ai.projects import AIProjectClient
        from azure.identity import DefaultAzureCredential
    except ImportError as exc:
        raise RuntimeError("azure-ai-projects SDK not installed.") from exc

    if not settings.azure_ai_foundry_project_endpoint:
        raise RuntimeError("AZURE_AI_FOUNDRY_PROJECT_ENDPOINT is not configured.")

    return AIProjectClient(
        endpoint=settings.azure_ai_foundry_project_endpoint,
        credential=DefaultAzureCredential(),
    )


def build_foundry_openai_client(settings: Settings):
    if settings.azure_ai_foundry_auth == "managed-identity":
        project = build_project_client(settings)
        return project.get_openai_client(), project

    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError("openai SDK not installed.") from exc

    if not settings.azure_ai_foundry_project_endpoint or not settings.azure_ai_foundry_api_key:
        raise RuntimeError("Foundry project endpoint or API key is not configured.")

    base_url = settings.azure_ai_foundry_project_endpoint.rstrip("/") + "/openai/v1"
    return OpenAI(base_url=base_url, api_key=settings.azure_ai_foundry_api_key), None


def close_foundry_project(project: object | None) -> None:
    if project is not None and hasattr(project, "close"):
        project.close()


def chat_request_to_foundry_input(
    chat_request: ChatRequest,
    iter_parts: Callable[[Any], list[Any]],
) -> list[dict[str, object]]:
    items: list[dict[str, object]] = []
    for msg in chat_request.messages:
        parts = iter_parts(msg)
        content: list[dict[str, str]] = []
        content_type = "output_text" if msg.role == "assistant" else "input_text"
        for part in parts:
            if (part.type or "text") != "text":
                continue
            text = (part.text or "").strip()
            if text:
                content.append({"type": content_type, "text": text})
        if content:
            items.append({"role": msg.role, "content": content})
    return items


def extract_url_citations(response: object) -> list[dict[str, str | int | None]]:
    citations: list[dict[str, str | int | None]] = []
    output = getattr(response, "output", None) or []
    for item in output:
        if getattr(item, "type", None) != "message":
            continue
        for content in getattr(item, "content", None) or []:
            if getattr(content, "type", None) != "output_text":
                continue
            for idx, annotation in enumerate(getattr(content, "annotations", None) or []):
                annotation_type = getattr(annotation, "type", None)
                if annotation_type != "url_citation":
                    continue
                citations.append(
                    {
                        "title": getattr(annotation, "title", None),
                        "url": getattr(annotation, "url", None),
                        "index": idx,
                    }
                )
    return citations
